import os
import socket
from contextlib import asynccontextmanager
from datetime import datetime, timezone, date
from enum import Enum
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException, Query, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, field_validator
from sqlalchemy import Boolean, Date, DateTime, Integer, String, Text, create_engine, select, text, func, or_
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError, DBAPIError


class Base(DeclarativeBase):
    pass


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(10), default="medium")
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class Priority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class TaskInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=4000)
    priority: Priority = Priority.medium
    completed: bool = False
    due_date: Optional[date] = None

    @field_validator("title")
    @classmethod
    def strip_title(cls, value):
        if not value.strip():
            raise ValueError("Title cannot be blank")
        return value.strip()


class TaskPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=4000)
    priority: Optional[Priority] = None
    completed: Optional[bool] = None
    due_date: Optional[date] = None

    @field_validator("title", "description", "priority", "completed", mode="before")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value

    @field_validator("title")
    @classmethod
    def strip_title(cls, value):
        return TaskInput.strip_title(value)


class TaskOutput(TaskInput):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def utc_timestamps(cls, value):
        # SQLite test storage drops timezone information; the API always returns UTC.
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def database_url():
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    return URL.create("postgresql+psycopg", username=os.getenv("DB_USER", "taskmanager"),
                      password=os.environ.get("DB_PASSWORD", ""), host=os.getenv("DB_HOST", "localhost"),
                      port=int(os.getenv("DB_PORT", "5432")), database=os.getenv("DB_NAME", "taskmanager"),
                      query={"sslmode": os.getenv("DB_SSLMODE", "require"), "connect_timeout": "5"})


def create_app(url=None, initialize=False):
    engine = create_engine(url or database_url(), pool_pre_ping=True,
                           **({"connect_args": {"check_same_thread": False}} if str(url).startswith("sqlite") else {}))
    factory = sessionmaker(engine, expire_on_commit=False)

    @asynccontextmanager
    async def lifespan(application):
        if initialize:
            Base.metadata.create_all(engine)
        yield
        engine.dispose()

    api = FastAPI(title="Kubernetes Task Manager", lifespan=lifespan)
    api.state.engine = engine

    def session():
        with factory() as db:
            yield db

    @api.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Serving-Pod"] = socket.gethostname()
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'" if not request.url.path.startswith("/docs") else "frame-ancestors 'none'"
        response.headers["Cache-Control"] = "no-store"
        return response

    @api.exception_handler(OperationalError)
    @api.exception_handler(DBAPIError)
    async def unavailable(request, exc):
        return JSONResponse(status_code=503, content={"detail": "Database temporarily unavailable. Please retry."})

    @api.get("/health/live")
    def live():
        return {"status": "alive"}

    @api.get("/health/ready")
    def ready(db: Session = Depends(session)):
        db.execute(text("SELECT 1 FROM tasks LIMIT 1"))
        return {"status": "ready"}

    @api.get("/api/info")
    def info():
        return {"name": "Kubernetes Task Manager", "pod": socket.gethostname()}

    @api.get("/api/stats")
    def stats(db: Session = Depends(session)):
        total = db.scalar(select(func.count()).select_from(Task))
        done = db.scalar(select(func.count()).select_from(Task).where(Task.completed.is_(True)))
        high = db.scalar(select(func.count()).select_from(Task).where(Task.priority == "high", Task.completed.is_(False)))
        return {"total": total, "completed": done, "active": total - done, "high_priority": high}

    @api.get("/api/tasks", response_model=list[TaskOutput])
    def tasks(status: str = Query("all", pattern="^(all|active|completed)$"),
              priority: Optional[Priority] = None, q: str = Query("", max_length=160),
              limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0), db: Session = Depends(session)):
        query = select(Task)
        if status != "all":
            query = query.where(Task.completed == (status == "completed"))
        if priority:
            query = query.where(Task.priority == priority.value)
        if q.strip():
            escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            query = query.where(or_(Task.title.ilike(f"%{escaped}%", escape="\\"), Task.description.ilike(f"%{escaped}%", escape="\\")))
        return list(db.scalars(query.order_by(Task.created_at.desc(), Task.id.desc()).offset(offset).limit(limit)))

    def find(db, task_id):
        task = db.get(Task, task_id)
        if task is None:
            raise HTTPException(404, "Task not found")
        return task

    @api.post("/api/tasks", response_model=TaskOutput, status_code=201)
    def create(data: TaskInput, db: Session = Depends(session)):
        task = Task(**data.model_dump())
        db.add(task)
        db.commit()
        return task

    @api.get("/api/tasks/{task_id}", response_model=TaskOutput)
    def get(task_id: int, db: Session = Depends(session)):
        return find(db, task_id)

    @api.patch("/api/tasks/{task_id}", response_model=TaskOutput)
    def update(task_id: int, data: TaskPatch, db: Session = Depends(session)):
        task = find(db, task_id)
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(task, key, value)
        db.commit()
        return task

    @api.delete("/api/tasks/{task_id}", status_code=204)
    def delete(task_id: int, db: Session = Depends(session)):
        db.delete(find(db, task_id))
        db.commit()
        return Response(status_code=204)

    static = Path(__file__).parent / "static"
    api.mount("/static", StaticFiles(directory=static), name="static")

    @api.get("/", include_in_schema=False)
    def index():
        return FileResponse(static / "index.html")

    return api


app = create_app()

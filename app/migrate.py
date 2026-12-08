"""Idempotent initial schema migration, serialized across pod init containers."""
import time
from sqlalchemy import create_engine, text
from app.main import Base, database_url
from sqlalchemy.exc import OperationalError


def main():
    engine = create_engine(database_url(), pool_pre_ping=True)
    for attempt in range(60):
        try:
            with engine.begin() as connection:
                connection.execute(text("SELECT pg_advisory_xact_lock(7142026)"))
                Base.metadata.create_all(connection)
            break
        except OperationalError:
            if attempt == 59:
                raise
            time.sleep(5)
    engine.dispose()


if __name__ == "__main__":
    main()

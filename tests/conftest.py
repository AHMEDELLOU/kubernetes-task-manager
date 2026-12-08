import os
import pytest
from fastapi.testclient import TestClient
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    # SQLite is only a fast local test backend. CI also runs these against PostgreSQL.
    url = os.getenv("TEST_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    application = create_app(url, initialize=True)
    with TestClient(application) as test_client:
        for task in test_client.get('/api/tasks?limit=200').json():
            test_client.delete(f"/api/tasks/{task['id']}")
        yield test_client

"""Test setup: run the real app against a throwaway SQLite database.

The app builds its database engine from environment settings the moment
``backend`` is first imported, so the variables below must be set before that
import. Real environment variables win over ``.env``, which keeps the tests
away from your PostgreSQL data no matter what ``.env`` contains.
"""

import os
import tempfile
from pathlib import Path

_tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
_db_file = Path(_tmp_dir.name) / "test.db"

os.environ.update(
    POSTGRES_SERVER="localhost",
    POSTGRES_PORT="5432",
    POSTGRES_USER="test",
    POSTGRES_PASSWORD="test",
    POSTGRES_DB="test",
    POSTGRES_URL=f"sqlite+aiosqlite:///{_db_file.as_posix()}",
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

from backend.db.session import engine  # noqa: E402
from backend.main import app  # noqa: E402

assert engine.url.get_backend_name() == "sqlite", (
    "tests must never touch a real database"
)


@pytest.fixture(scope="session")
def client():
    # One TestClient for the whole run means one event loop, so the async
    # engine's pooled connections stay valid from one test to the next.
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_database(client):
    """Give every test empty tables."""

    async def reset():
        async with engine.begin() as connection:
            await connection.run_sync(SQLModel.metadata.drop_all)
            await connection.run_sync(SQLModel.metadata.create_all)

    client.portal.call(reset)


@pytest.fixture
def sql_statements():
    """Every SQL statement the app runs while a test is active."""
    statements: list[str] = []

    def record(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    yield statements
    event.remove(engine.sync_engine, "before_cursor_execute", record)


@pytest.fixture
def make_restaurant(client):
    def make(**overrides) -> int:
        body = {
            "name": "Test Kitchen",
            "cuisine_type": "thai",
            "is_open": True,
            "rating": 4.5,
            **overrides,
        }
        response = client.post("/api/restaurant", json=body)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    return make


@pytest.fixture
def make_order(client):
    def make(restaurant_id: int, **overrides) -> int:
        body = {
            "restaurant_id": restaurant_id,
            "customer_name": "Ada",
            "items_summary": "2x Pad Thai",
            "total_price": 20,
            "delivery_address": "1 Main Street",
            **overrides,
        }
        response = client.post("/api/order", json=body)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    return make

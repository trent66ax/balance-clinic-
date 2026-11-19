import atexit
import os
import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import MetaData, Table, inspect
from sqlalchemy.engine import make_url

temporary = tempfile.TemporaryDirectory(prefix="balance-tests-")
atexit.register(temporary.cleanup)
test_url = os.getenv("TEST_DATABASE_URL", f"sqlite:///{temporary.name}/test.db")
parsed_url = make_url(test_url)
if parsed_url.get_backend_name() != "sqlite" and not (parsed_url.database or "").endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL must refer to a disposable database ending in _test")

# Tests never use the application's real server credentials or production database.
os.environ.update(
    DATABASE_URL=test_url,
    APP_ENV="development",
    AUTO_CREATE_TABLES="false",
    SECRET_KEY="test-only-signing-key-not-for-production-123456",
    ADMIN_EMAIL="admin@balance.test",
    ADMIN_PASSWORD="test-only-admin-password-123",
)

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def migrated_engine():
    from app.db import engine

    if inspect(engine).get_table_names():
        pytest.fail("Use a NEW, EMPTY test database; existing records will not be deleted")
    alembic = Config(str(BACKEND / "alembic.ini"))
    command.upgrade(alembic, "head")
    yield engine
    command.downgrade(alembic, "base")
    # Alembic leaves its empty version table behind after downgrade to base.
    Table("alembic_version", MetaData()).drop(engine, checkfirst=True)
    engine.dispose()


@pytest.fixture
def database(migrated_engine):
    from app.models import Base

    with migrated_engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    return migrated_engine


@pytest.fixture
def client(database):
    from fastapi.testclient import TestClient
    from app.main import _hits, app

    _hits.clear()
    with TestClient(app) as connection:
        yield connection


@pytest.fixture
def admin_headers(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "admin@balance.test", "password": "test-only-admin-password-123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}

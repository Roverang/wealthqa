import os

# Must be set before the app is imported. Tests TRUNCATE this database.
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://wealthqa:wealthqa@127.0.0.1:5433/wealthqa_test",
)

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from alembic import command  # noqa: E402
from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import reset, seed  # noqa: E402

ALEMBIC = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))


@pytest.fixture(scope="session")
def schema():
    """Schema comes from the migrations, not from the ORM metadata."""
    assert engine.url.database.endswith("_test"), "refusing to wipe a non-test database"
    command.downgrade(ALEMBIC, "base")
    command.upgrade(ALEMBIC, "head")


@pytest.fixture
def clean_db(schema):
    with SessionLocal() as session, session.begin():
        reset(session)


@pytest.fixture
def seeded(clean_db):
    with SessionLocal() as session, session.begin():
        seed(session)


@pytest.fixture
def api(clean_db):
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.db import engine
from tests.conftest import ALEMBIC


def test_migrations_match_models(schema):
    command.check(ALEMBIC)  # raises if autogenerate would produce any change


def test_migrations_are_reversible(clean_db):
    command.downgrade(ALEMBIC, "base")
    command.upgrade(ALEMBIC, "head")
    command.check(ALEMBIC)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE holdings SET units = -1 WHERE id = 1",
        "UPDATE holdings SET cost_basis = -0.01 WHERE id = 1",
        "UPDATE transactions SET nav_per_unit = NULL WHERE status = 'SETTLED'",
        "UPDATE transactions SET status = 'DONE' WHERE id = 1",
        "UPDATE transactions SET idempotency_key = 'seed-0002' WHERE id = 1",
        "UPDATE transactions SET portfolio_id = 9999 WHERE id = 1",
        "UPDATE nav_history SET nav_per_unit = 0 WHERE id = 1",
        "UPDATE funds SET management_fee_rate = 0.5 WHERE id = 1",
        "DELETE FROM funds WHERE id = 1",
    ],
)
def test_database_rejects_bad_writes_even_without_the_application(seeded, statement):
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text(statement))

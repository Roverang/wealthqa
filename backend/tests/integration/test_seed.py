from sqlalchemy import text

from app.db import SessionLocal, engine
from app.seed import reset, seed

FINGERPRINT = """
SELECT md5(string_agg(row, '|' ORDER BY row)) FROM (
  SELECT concat_ws(',', reference, type, status, trade_date, amount, units, nav_per_unit) AS row
  FROM transactions
  UNION ALL
  SELECT concat_ws(',', fund_id, nav_date, gross_assets, nav_per_unit) FROM nav_history
  UNION ALL
  SELECT concat_ws(',', portfolio_id, fund_id, fee_amount) FROM fee_charges
) x
"""


def _fingerprint():
    with engine.connect() as connection:
        return connection.scalar(text(FINGERPRINT))


def test_seed_is_deterministic(seeded):
    first = _fingerprint()
    with SessionLocal() as session, session.begin():
        reset(session)
        seed(session)
    assert _fingerprint() == first


def test_every_published_nav_satisfies_the_formula(seeded):
    with engine.connect() as connection:
        bad = connection.scalar(
            text(
                "SELECT count(*) FROM nav_history WHERE units_outstanding > 0 AND "
                "nav_per_unit <> round((gross_assets - liabilities) / units_outstanding, 6)"
            )
        )
    assert bad == 0

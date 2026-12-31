"""Rollback and concurrency behaviour against real PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from app.db import engine
from tests.helpers import funded_position, nav, ok, settle, trade, units_held


@pytest.fixture
def commit_failure():
    """A deferred trigger that fails at COMMIT, after every row has already been written."""
    with engine.begin() as c:
        c.execute(
            text(
                "CREATE FUNCTION boom() RETURNS trigger LANGUAGE plpgsql AS "
                "$$ BEGIN RAISE EXCEPTION 'injected failure'; END $$"
            )
        )
        c.execute(
            text(
                "CREATE CONSTRAINT TRIGGER boom AFTER UPDATE ON transactions "
                "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION boom()"
            )
        )
    yield
    with engine.begin() as c:
        c.execute(text("DROP TRIGGER boom ON transactions"))
        c.execute(text("DROP FUNCTION boom"))


def test_failed_settlement_leaves_holding_and_status_untouched(api, request):
    portfolio, fund = funded_position(api)
    txn = ok(trade(api, portfolio, fund, "REDEMPTION", "2026-01-06", "40"))
    ok(nav(api, fund, "2026-01-06", "10000"))
    request.getfixturevalue("commit_failure")

    assert settle(api, txn).status_code == 500
    assert units_held(api, portfolio) == "100.000000"
    assert ok(api.get("/api/transactions?status=PENDING"))[0]["amount"] is None


def _in_parallel(*calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return sorted(f.result().status_code for f in [pool.submit(c) for c in calls])


def test_concurrent_redemptions_cannot_oversell(api):
    portfolio, fund = funded_position(api)

    def redeem():
        return trade(api, portfolio, fund, "REDEMPTION", "2026-01-06", "100")

    for _ in range(5):
        assert _in_parallel(redeem, redeem) == [201, 422]
        pending = ok(api.get("/api/transactions?status=PENDING"))
        assert len(pending) == 1
        ok(api.post(f"/api/transactions/{pending[0]['id']}/cancel"))


def test_concurrent_identical_requests_create_one_transaction(api):
    portfolio, fund = funded_position(api)

    def redeem():
        return trade(api, portfolio, fund, "REDEMPTION", "2026-01-06", "10", key="same-key-01")

    assert _in_parallel(redeem, redeem, redeem) == [200, 200, 201]


def test_concurrent_settlement_applies_once(api):
    portfolio, fund = funded_position(api)
    txn = ok(trade(api, portfolio, fund, "REDEMPTION", "2026-01-06", "40"))
    ok(nav(api, fund, "2026-01-06", "10000"))
    assert _in_parallel(lambda: settle(api, txn), lambda: settle(api, txn)) == [200, 409]
    assert units_held(api, portfolio) == "60.000000"

"""Boundary values, invalid inputs, duplicates and invalid state transitions."""

import pytest

from tests.helpers import (
    client_body,
    error,
    funded_position,
    make_fund,
    make_portfolio,
    nav,
    ok,
    settle,
    trade,
    units_held,
)


@pytest.mark.parametrize("amount", ["0", "-1", "1000.001", "NaN", "Infinity", "ten", None])
def test_invalid_subscription_amounts(api, amount):
    response = trade(api, make_portfolio(api), make_fund(api), "SUBSCRIPTION", "2026-01-05", amount)
    assert response.status_code == 422, response.text


def test_minimum_subscription_boundary(api):
    portfolio, fund = make_portfolio(api), make_fund(api)
    args = (api, portfolio, fund, "SUBSCRIPTION", "2026-01-05")
    error(trade(*args, "999.99"), 422, "BELOW_MINIMUM")
    ok(trade(*args, "1000.00"), 201)


def test_redeeming_more_than_held_is_refused_and_exact_holding_allowed(api):
    portfolio, fund = funded_position(api)
    args = (api, portfolio, fund, "REDEMPTION", "2026-01-06")
    error(trade(*args, "100.000001"), 422, "INSUFFICIENT_HOLDINGS")
    ok(trade(*args, "100.000000"), 201)


def test_pending_redemptions_reserve_units(api):
    portfolio, fund = funded_position(api)
    ok(trade(api, portfolio, fund, "REDEMPTION", "2026-01-06", "70"))
    error(
        trade(api, portfolio, fund, "REDEMPTION", "2026-01-06", "31"), 422, "INSUFFICIENT_HOLDINGS"
    )


def test_cancelling_releases_reserved_units(api):
    portfolio, fund = funded_position(api)
    held = ok(trade(api, portfolio, fund, "REDEMPTION", "2026-01-06", "100"))
    ok(api.post(f"/api/transactions/{held['id']}/cancel"))
    ok(trade(api, portfolio, fund, "REDEMPTION", "2026-01-06", "100"), 201)
    assert units_held(api, portfolio) == "100.000000"


def test_idempotent_replay_does_not_duplicate(api):
    portfolio, fund = make_portfolio(api), make_fund(api)
    args = (api, portfolio, fund, "SUBSCRIPTION", "2026-01-05")
    first = ok(trade(*args, "1000.00", key="key-0000001"), 201)
    again = ok(trade(*args, "1000", key="key-0000001"), 200)
    assert again["id"] == first["id"]
    assert len(ok(api.get("/api/transactions"))) == 1
    error(trade(*args, "2000.00", key="key-0000001"), 409, "IDEMPOTENCY_CONFLICT")


def test_idempotency_key_is_mandatory(api):
    body = dict(
        portfolio_id=1, fund_id=1, type="SUBSCRIPTION", trade_date="2026-01-05", amount="1000"
    )
    error(api.post("/api/transactions", json=body), 422, "VALIDATION_ERROR")


@pytest.mark.parametrize(
    "first,second",
    [("settle", "settle"), ("settle", "cancel"), ("cancel", "settle"), ("cancel", "cancel")],
)
def test_terminal_states_cannot_change(api, first, second):
    portfolio, fund = make_portfolio(api), make_fund(api)
    txn = ok(trade(api, portfolio, fund, "SUBSCRIPTION", "2026-01-05", "1000"))
    ok(nav(api, fund, "2026-01-05"))
    ok(api.post(f"/api/transactions/{txn['id']}/{first}"))
    error(api.post(f"/api/transactions/{txn['id']}/{second}"), 409, "INVALID_STATE")


def test_cannot_settle_without_nav(api):
    txn = ok(trade(api, make_portfolio(api), make_fund(api), "SUBSCRIPTION", "2026-01-05", "1000"))
    error(settle(api, txn), 409, "NAV_NOT_AVAILABLE")


def test_cannot_trade_at_an_already_published_price(api):
    portfolio, fund = funded_position(api)
    error(
        trade(api, portfolio, fund, "SUBSCRIPTION", "2026-01-05", "1000"), 422, "TRADE_DATE_PRICED"
    )


def test_nav_rules(api):
    portfolio, fund = funded_position(api)
    error(nav(api, fund, "2026-01-05", "10000"), 409, "NAV_DATE_NOT_ALLOWED")
    error(nav(api, fund, "2026-01-06", "100", "100"), 422, "NEGATIVE_NAV")
    ok(trade(api, portfolio, fund, "SUBSCRIPTION", "2026-01-06", "1000"))
    error(nav(api, fund, "2026-01-07", "10000"), 409, "PENDING_TRADES")


def test_fund_without_units_must_report_zero_assets(api):
    error(nav(api, make_fund(api), "2026-01-05", "100"), 422, "NO_UNITS")


def test_unverified_client_cannot_open_a_portfolio(api):
    client = ok(api.post("/api/clients", json=client_body()))
    error(
        api.post("/api/portfolios", json={"client_id": client["id"], "name": "Core"}),
        409,
        "KYC_NOT_VERIFIED",
    )


def test_duplicate_email_is_case_insensitive(api):
    ok(api.post("/api/clients", json=client_body(email="dup@example.test")))
    error(
        api.post("/api/clients", json=client_body(email="DUP@example.test")),
        409,
        "DUPLICATE_CLIENT",
    )


def test_kyc_runs_once(api):
    client = ok(api.post("/api/clients", json=client_body()))
    ok(api.post(f"/api/clients/{client['id']}/kyc"))
    error(api.post(f"/api/clients/{client['id']}/kyc"), 409, "INVALID_STATE")


@pytest.mark.parametrize(
    "override",
    [{"country": "gbr"}, {"email": "nope"}, {"risk_profile": "YOLO"}, {"surprise": 1}],
)
def test_invalid_client_payloads(api, override):
    error(api.post("/api/clients", json=client_body(**override)), 422, "VALIDATION_ERROR")


@pytest.mark.parametrize(
    "path",
    [
        "/api/clients/999",
        "/api/portfolios/999/valuation",
        "/api/funds/999/nav",
        "/api/reconciliation/runs/999",
    ],
)
def test_unknown_resources_return_404(api, path):
    error(api.get(path), 404, "NOT_FOUND")

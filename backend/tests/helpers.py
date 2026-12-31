import itertools
import uuid

_sequence = itertools.count(1)


def ok(response, status=None):
    expected = [status] if status else [200, 201]
    assert response.status_code in expected, f"{response.status_code}: {response.text}"
    return response.json()


def error(response, status, code):
    assert response.status_code == status, f"{response.status_code}: {response.text}"
    assert response.json()["error"]["code"] == code, response.text


def client_body(**overrides):
    n = next(_sequence)
    body = dict(
        full_name=f"Test Person {n}",
        email=f"person{n}@example.test",
        date_of_birth="1990-01-01",
        country="GB",
        risk_profile="BALANCED",
        id_document_ref="SYN-12345678",
    )
    return {**body, **overrides}


def make_portfolio(api):
    client = ok(api.post("/api/clients", json=client_body()))
    ok(api.post(f"/api/clients/{client['id']}/kyc"))
    return ok(api.post("/api/portfolios", json={"client_id": client["id"], "name": "Core"}))["id"]


def make_fund(api, **overrides):
    body = dict(
        code=f"T-{next(_sequence):04d}",
        name="Test Fund",
        category="Equity",
        management_fee_rate="0.010000",
        min_subscription="1000.00",
        initial_nav="100.000000",
    )
    return ok(api.post("/api/funds", json={**body, **overrides}))["id"]


def nav(api, fund, day, gross="0", liabilities="0"):
    body = {"nav_date": day, "gross_assets": gross, "liabilities": liabilities}
    return api.post(f"/api/funds/{fund}/nav", json=body)


def trade(api, portfolio, fund, kind, day, quantity, key=None):
    field = "amount" if kind == "SUBSCRIPTION" else "units"
    body = {"portfolio_id": portfolio, "fund_id": fund, "type": kind, "trade_date": day}
    return api.post(
        "/api/transactions",
        json={**body, field: quantity},
        headers={"Idempotency-Key": key or uuid.uuid4().hex},
    )


def settle(api, txn):
    return api.post(f"/api/transactions/{txn['id']}/settle")


def funded_position(api):
    """One portfolio holding exactly 100 units bought at 100.000000 on 2026-01-05."""
    portfolio, fund = make_portfolio(api), make_fund(api)
    txn = ok(trade(api, portfolio, fund, "SUBSCRIPTION", "2026-01-05", "10000.00"))
    ok(nav(api, fund, "2026-01-05"))
    ok(settle(api, txn))
    return portfolio, fund


def units_held(api, portfolio):
    positions = ok(api.get(f"/api/portfolios/{portfolio}/valuation"))["positions"]
    return positions[0]["units"] if positions else "0"

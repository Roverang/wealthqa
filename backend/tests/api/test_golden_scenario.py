"""End-to-end financial scenario. Every expected number below was worked out by hand."""

from tests.helpers import make_fund, make_portfolio, nav, ok, settle, trade


def test_subscribe_value_redeem_and_charge_fees(api):
    alice, bob, fund = make_portfolio(api), make_portfolio(api), make_fund(api)

    # 5 Jan: launch NAV 100. 10,000 buys 100 units.
    first = ok(trade(api, alice, fund, "SUBSCRIPTION", "2026-01-05", "10000.00"))
    assert ok(nav(api, fund, "2026-01-05"))["nav_per_unit"] == "100.000000"
    assert ok(settle(api, first))["units"] == "100.000000"

    # 6 Jan: (10,600 - 100) / 100 = 105
    assert ok(nav(api, fund, "2026-01-06", "10600.00", "100.00"))["nav_per_unit"] == "105.000000"

    # 7 Jan: 11,000 / 100 = 110. 5,000 / 110 = 45.454545 (rounded down)
    second = ok(trade(api, bob, fund, "SUBSCRIPTION", "2026-01-07", "5000.00"))
    assert ok(nav(api, fund, "2026-01-07", "11000.00"))["units_outstanding"] == "100.000000"
    assert ok(settle(api, second))["units"] == "45.454545"

    # 8 Jan: 16,000 / 145.454545 = 110.000000. 40 units redeem for 4,400.
    redemption = ok(trade(api, alice, fund, "REDEMPTION", "2026-01-08", "40"))
    assert ok(nav(api, fund, "2026-01-08", "16000.00"))["nav_per_unit"] == "110.000000"
    assert ok(settle(api, redemption))["amount"] == "4400.00"

    position = ok(api.get(f"/api/portfolios/{alice}/valuation"))["positions"][0]
    assert position["units"] == "60.000000"
    assert position["market_value"] == "6600.00"
    assert position["cost_basis"] == "6000.00"
    assert position["unrealised_gain"] == "600.00"
    assert ok(api.get("/api/dashboard/summary"))["aum"] == "11600.00"  # 6,600 + 5,000

    # Valuation as at 6 Jan uses that day's NAV and only trades to date.
    assert ok(api.get("/api/dashboard/summary?as_of=2026-01-06"))["aum"] == "10500.00"

    # Fees 5-8 Jan at 1%:
    #   alice (10,000 + 10,500 + 11,000 + 6,600) x 0.01 / 365 = 1.0438 -> 1.04
    #   bob   (4,999.99995 x 2)                  x 0.01 / 365 = 0.2740 -> 0.27
    body = {"period_start": "2026-01-05", "period_end": "2026-01-08"}
    charges = ok(api.post("/api/fees/calculate", json=body))
    assert {c["portfolio_id"]: c["fee_amount"] for c in charges} == {alice: "1.04", bob: "0.27"}
    assert api.post("/api/fees/calculate", json=body).status_code == 409

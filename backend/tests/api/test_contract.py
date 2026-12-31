import pytest

from tests.helpers import ok

pytestmark = pytest.mark.regression

EXPECTED = {
    "GET /api/health",
    "GET /api/stats",
    "GET /api/qa/summary",
    "GET /api/clients",
    "POST /api/clients",
    "GET /api/clients/{client_id}",
    "POST /api/clients/{client_id}/kyc",
    "GET /api/funds",
    "POST /api/funds",
    "GET /api/funds/{fund_id}/nav",
    "POST /api/funds/{fund_id}/nav",
    "GET /api/portfolios",
    "POST /api/portfolios",
    "GET /api/portfolios/{portfolio_id}/valuation",
    "GET /api/dashboard/summary",
    "GET /api/transactions",
    "POST /api/transactions",
    "POST /api/transactions/{transaction_id}/settle",
    "POST /api/transactions/{transaction_id}/cancel",
    "GET /api/fees",
    "POST /api/fees/calculate",
    "GET /api/reconciliation/datasets",
    "GET /api/reconciliation/runs",
    "POST /api/reconciliation/runs",
    "GET /api/reconciliation/runs/{run_id}",
    "GET /api/reconciliation/runs/{run_id}/exceptions.csv",
}


def test_endpoint_inventory_is_stable(api):
    paths = ok(api.get("/openapi.json"))["paths"]
    assert {f"{m.upper()} {p}" for p, ops in paths.items() for m in ops} == EXPECTED


def test_money_is_serialised_as_strings_not_floats(api, seeded):
    summary = ok(api.get("/api/dashboard/summary"))
    assert isinstance(summary["aum"], str)
    assert all(isinstance(p["market_value"], str) for p in summary["portfolios"])


def test_qa_summary_reports_unavailable_without_results(api, monkeypatch, tmp_path):
    monkeypatch.setenv("QA_RESULTS_PATH", str(tmp_path / "missing.json"))
    assert ok(api.get("/api/qa/summary")) == {"available": False}

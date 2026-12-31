"""Generates postman/WealthQA.postman_collection.json (run after changing requests here)."""

import json

from common import ROOT


def request(name, method, path, status, body=None, tests=(), headers=(), pre=()):
    script = [f"pm.test('status {status}', () => pm.response.to.have.status({status}));", *tests]
    item = {
        "name": name,
        "request": {
            "method": method,
            "url": "{{baseUrl}}" + path,
            "header": [{"key": "Content-Type", "value": "application/json"}]
            + [{"key": k, "value": v} for k, v in headers],
        },
        "event": [{"listen": "test", "script": {"exec": script}}],
    }
    if body:
        item["request"]["body"] = {"mode": "raw", "raw": json.dumps(body)}
    if pre:
        item["event"].append({"listen": "prerequest", "script": {"exec": list(pre)}})
    return item


def keep(variable, field="id"):
    return f"pm.collectionVariables.set('{variable}', pm.response.json().{field});"


def code(expected):
    return f"pm.test('{expected}', () => pm.expect(pm.response.json().error.code).to.eql('{expected}'));"


def equals(field, expected):
    return (
        f"pm.test('{field} = {expected}', () => "
        f"pm.expect(pm.response.json().{field}).to.eql({json.dumps(expected)}));"
    )


def trade(name, status, kind, quantity, key="{{$guid}}", tests=()):
    field = "amount" if kind == "SUBSCRIPTION" else "units"
    body = {"portfolio_id": "{{portfolioId}}", "fund_id": "{{fundId}}", "type": kind,
            "trade_date": "2026-11-02", field: quantity}
    return request(name, "POST", "/api/transactions", status, body, tests,
                   headers=[("Idempotency-Key", key)])


ITEMS = [
    request("Health", "GET", "/api/health", 200),
    request("Create client", "POST", "/api/clients", 201,
            {"full_name": "Postman Synthetic", "email": "pm{{run}}@example.test",
             "date_of_birth": "1988-02-02", "country": "SG", "risk_profile": "GROWTH",
             "id_document_ref": "SYN-20000001"},
            [keep("clientId"), equals("kyc_status", "PENDING")],
            pre=["pm.collectionVariables.set('run', Date.now());"]),
    request("Run KYC", "POST", "/api/clients/{{clientId}}/kyc", 200,
            tests=[equals("kyc_status", "VERIFIED")]),
    request("Open portfolio", "POST", "/api/portfolios", 201,
            {"client_id": "{{clientId}}", "name": "Postman Portfolio"}, [keep("portfolioId")]),
    request("Create fund", "POST", "/api/funds", 201,
            {"code": "PM-{{run}}", "name": "Postman Test Fund", "category": "Test",
             "management_fee_rate": "0.01", "min_subscription": "1000", "initial_nav": "10"},
            [keep("fundId")]),
    trade("Reject below minimum", 422, "SUBSCRIPTION", "999.99", tests=[code("BELOW_MINIMUM")]),
    trade("Reject negative amount", 422, "SUBSCRIPTION", "-5", tests=[code("VALIDATION_ERROR")]),
    trade("Subscribe", 201, "SUBSCRIPTION", "2500.00", "pm-sub-{{run}}", [keep("txnId")]),
    trade("Replay is idempotent", 200, "SUBSCRIPTION", "2500.00", "pm-sub-{{run}}",
          ["pm.test('same transaction', () => pm.expect(pm.response.json().id)"
           ".to.eql(Number(pm.collectionVariables.get('txnId'))));"]),
    trade("Conflicting replay", 409, "SUBSCRIPTION", "2600.00", "pm-sub-{{run}}",
          [code("IDEMPOTENCY_CONFLICT")]),
    request("Settle without NAV", "POST", "/api/transactions/{{txnId}}/settle", 409,
            tests=[code("NAV_NOT_AVAILABLE")]),
    request("Publish launch NAV", "POST", "/api/funds/{{fundId}}/nav", 201,
            {"nav_date": "2026-11-02", "gross_assets": "0"}, [equals("nav_per_unit", "10.000000")]),
    request("Settle", "POST", "/api/transactions/{{txnId}}/settle", 200,
            tests=[equals("units", "250.000000")]),
    request("Settle twice", "POST", "/api/transactions/{{txnId}}/settle", 409,
            tests=[code("INVALID_STATE")]),
    request("Valuation", "GET", "/api/portfolios/{{portfolioId}}/valuation", 200,
            tests=[equals("total_market_value", "2500.00")]),
    request("Redeem too many units", "POST", "/api/transactions", 422,
            {"portfolio_id": "{{portfolioId}}", "fund_id": "{{fundId}}", "type": "REDEMPTION",
             "trade_date": "2026-11-03", "units": "250.000001"},
            [code("INSUFFICIENT_HOLDINGS")], headers=[("Idempotency-Key", "{{$guid}}")]),
    request("Reconcile demo dataset", "POST", "/api/reconciliation/runs", 201,
            {"dataset": "DEMO_DISCREPANCY"}, [equals("exception_count", 7)]),
    request("Reconcile baseline", "POST", "/api/reconciliation/runs", 201,
            {"dataset": "BASELINE"}, [equals("exception_count", 0)]),
]

collection = {
    "info": {"name": "WealthQA API",
             "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
             "description": "Run in order against a seeded database."},
    "variable": [{"key": "baseUrl", "value": "http://127.0.0.1:8000"}],
    "item": ITEMS,
}
target = ROOT / "postman" / "WealthQA.postman_collection.json"
target.write_text(json.dumps(collection, indent=2) + "\n", encoding="utf-8", newline="\n")
print(f"{len(ITEMS)} requests -> {target.relative_to(ROOT)}")

import pytest
from sqlalchemy import text

from app.db import engine
from tests.helpers import ok

# Specified here independently of the seed's injection table.
EXPECTED_DEMO = {
    ("AMOUNT_MISMATCH", "TXN-SEED-0003", "125.500000"),
    ("UNITS_MISMATCH", "TXN-SEED-0007", "-1.000000"),
    ("MISSING_IN_CUSTODIAN", "TXN-SEED-0011", None),
    ("DUPLICATE_IN_CUSTODIAN", "TXN-SEED-0015", "1.000000"),
    ("TRADE_DATE_MISMATCH", "TXN-SEED-0019", "1.000000"),
    ("MISSING_IN_LEDGER", "EXT-90001", None),
    ("HOLDING_MISMATCH", None, "10.000000"),
}


def run(api, dataset):
    return ok(api.post("/api/reconciliation/runs", json={"dataset": dataset}), 201)


def found(result):
    return {(e["exception_type"], e["reference"], e["difference"]) for e in result["exceptions"]}


def sql(statement):
    with engine.begin() as connection:
        connection.execute(text(statement))


def test_baseline_is_clean(api, seeded):
    result = run(api, "BASELINE")
    assert result["exceptions"] == []
    assert result["matched_count"] == result["internal_count"] == result["custodian_count"] > 0


def test_demo_dataset_reports_exactly_the_injected_breaks(api, seeded):
    result = run(api, "DEMO_DISCREPANCY")
    assert found(result) == EXPECTED_DEMO
    assert result["exception_count"] == 7
    assert result["matched_count"] == result["internal_count"] - 5


@pytest.mark.parametrize("delta,breaks", [("0.01", 0), ("-0.01", 0), ("0.02", 1), ("-0.02", 1)])
def test_amount_tolerance_boundary(api, seeded, delta, breaks):
    sql(
        f"UPDATE custodian_transactions SET amount = amount + ({delta}) "
        "WHERE dataset = 'BASELINE' AND reference = 'TXN-SEED-0001'"
    )
    assert run(api, "BASELINE")["exception_count"] == breaks


@pytest.mark.parametrize("delta,breaks", [("0.000001", 0), ("0.000002", 1)])
def test_units_tolerance_boundary(api, seeded, delta, breaks):
    sql(
        f"UPDATE custodian_transactions SET units = units + {delta} "
        "WHERE dataset = 'BASELINE' AND reference = 'TXN-SEED-0001'"
    )
    assert run(api, "BASELINE")["exception_count"] == breaks


def test_wrong_attributes_are_reported(api, seeded):
    sql(
        "UPDATE custodian_transactions SET fund_code = 'WQ-XX' "
        "WHERE dataset = 'BASELINE' AND reference = 'TXN-SEED-0001'"
    )
    assert [e["exception_type"] for e in run(api, "BASELINE")["exceptions"]] == [
        "ATTRIBUTE_MISMATCH"
    ]


def test_tampered_holdings_table_is_detected(api, seeded):
    sql("UPDATE holdings SET units = units + 1 WHERE id = 1")
    result = run(api, "BASELINE")
    assert [e["exception_type"] for e in result["exceptions"]] == ["POSITION_INTEGRITY_BREAK"]
    assert result["exceptions"][0]["difference"] == "1.000000"


def test_exceptions_export_as_csv(api, seeded):
    result = run(api, "DEMO_DISCREPANCY")
    lines = api.get(f"/api/reconciliation/runs/{result['id']}/exceptions.csv").text.splitlines()
    assert lines[0].startswith("exception_type,severity,reference")
    assert len(lines) == 8

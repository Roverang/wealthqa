"""Reconciliation engine. Each break category is one SQL file in sql/reconciliation."""

from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.errors import NotFound
from app.models import (
    CustodianStatement,
    CustodianTransaction,
    ReconException,
    ReconRun,
    Transaction,
)

SQL_DIR = Path(__file__).resolve().parents[2] / "sql" / "reconciliation"
AMOUNT_TOLERANCE = "0.01"
UNITS_TOLERANCE = "0.000001"


def run_reconciliation(session: Session, dataset: str) -> ReconRun:
    statement = session.get(CustodianStatement, dataset)
    if not statement:
        raise NotFound("Custodian dataset")
    params = {
        "dataset": dataset,
        "as_of": statement.statement_date,
        "amount_tolerance": AMOUNT_TOLERANCE,
        "units_tolerance": UNITS_TOLERANCE,
    }
    exceptions = [
        ReconException(**row._mapping)
        for path in sorted(SQL_DIR.glob("*.sql"))
        for row in session.execute(text(path.read_text(encoding="utf-8")), params)
    ]
    internal = session.scalars(
        select(Transaction.reference).where(
            Transaction.status == "SETTLED", Transaction.trade_date <= statement.statement_date
        )
    ).all()
    custodian_count = session.scalar(
        select(func.count(CustodianTransaction.id)).where(CustodianTransaction.dataset == dataset)
    )
    broken = {e.reference for e in exceptions if e.reference}
    run = ReconRun(
        dataset=dataset,
        statement_date=statement.statement_date,
        internal_count=len(internal),
        custodian_count=custodian_count,
        matched_count=sum(1 for reference in internal if reference not in broken),
        exception_count=len(exceptions),
        exceptions=exceptions,
    )
    session.add(run)
    session.flush()
    return run

import csv
import io
import json
import os
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models, schemas
from app.db import get_session
from app.errors import Conflict, NotFound
from app.services import fees, funds, ledger, onboarding, reconciliation, trading, valuation

router = APIRouter(prefix="/api")
Db = Annotated[Session, Depends(get_session, scope="function")]
QA_PATH = Path(__file__).resolve().parents[1] / "qa_results" / "latest.json"


def _get(session: Session, model, key, label: str):
    found = session.get(model, key)
    if not found:
        raise NotFound(label)
    return found


@router.get("/health", tags=["system"])
def health(db: Db):
    db.execute(select(1))
    return {"status": "ok"}


@router.get("/clients", response_model=list[schemas.ClientOut], tags=["onboarding"])
def list_clients(db: Db):
    return db.scalars(select(models.Client).order_by(models.Client.id)).all()


@router.post("/clients", response_model=schemas.ClientOut, status_code=201, tags=["onboarding"])
def create_client(body: schemas.ClientIn, db: Db):
    return onboarding.create_client(db, body.model_dump())


@router.get("/clients/{client_id}", response_model=schemas.ClientOut, tags=["onboarding"])
def get_client(client_id: int, db: Db):
    return _get(db, models.Client, client_id, "Client")


@router.post("/clients/{client_id}/kyc", response_model=schemas.ClientOut, tags=["onboarding"])
def run_kyc(client_id: int, db: Db):
    """Simulated, rule-based KYC check."""
    return onboarding.run_kyc(db, client_id)


def _fund_out(db: Session, fund: models.Fund) -> schemas.FundOut:
    out = schemas.FundOut.model_validate(fund)
    nav = ledger.latest_nav(db, fund.id)
    if nav:
        out.latest_nav, out.latest_nav_date = nav.nav_per_unit, nav.nav_date
    return out


@router.get("/funds", response_model=list[schemas.FundOut], tags=["funds"])
def list_funds(db: Db):
    return [_fund_out(db, f) for f in db.scalars(select(models.Fund).order_by(models.Fund.id))]


@router.post("/funds", response_model=schemas.FundOut, status_code=201, tags=["funds"])
def create_fund(body: schemas.FundIn, db: Db):
    if db.scalar(select(models.Fund.id).where(models.Fund.code == body.code)):
        raise Conflict("DUPLICATE_FUND", "Fund code already exists")
    fund = models.Fund(**body.model_dump())
    db.add(fund)
    db.flush()
    return _fund_out(db, fund)


@router.get("/funds/{fund_id}/nav", response_model=list[schemas.NavOut], tags=["nav"])
def nav_history(fund_id: int, db: Db):
    _get(db, models.Fund, fund_id, "Fund")
    query = select(models.NavRecord).where(models.NavRecord.fund_id == fund_id)
    return db.scalars(query.order_by(models.NavRecord.nav_date)).all()


@router.post("/funds/{fund_id}/nav", response_model=schemas.NavOut, status_code=201, tags=["nav"])
def publish_nav(fund_id: int, body: schemas.NavIn, db: Db):
    return funds.publish_nav(db, fund_id, **body.model_dump())


@router.get("/portfolios", response_model=list[schemas.PortfolioOut], tags=["portfolios"])
def list_portfolios(db: Db):
    return db.scalars(select(models.Portfolio).order_by(models.Portfolio.id)).all()


@router.post(
    "/portfolios", response_model=schemas.PortfolioOut, status_code=201, tags=["portfolios"]
)
def create_portfolio(body: schemas.PortfolioIn, db: Db):
    return onboarding.create_portfolio(db, body.client_id, body.name)


@router.get(
    "/portfolios/{portfolio_id}/valuation",
    response_model=schemas.ValuationOut,
    tags=["portfolios"],
)
def portfolio_valuation(portfolio_id: int, db: Db, as_of: date | None = None):
    portfolio = _get(db, models.Portfolio, portfolio_id, "Portfolio")
    rows = [r for r in valuation.value_positions(db, as_of) if r["portfolio_id"] == portfolio_id]
    total = sum((r["market_value"] for r in rows), start=valuation.Decimal("0.00"))
    return {"portfolio": portfolio, "total_market_value": total, "positions": rows}


@router.get("/dashboard/summary", response_model=schemas.SummaryOut, tags=["portfolios"])
def dashboard_summary(db: Db, as_of: date | None = None):
    return valuation.dashboard_summary(db, as_of)


@router.get("/transactions", response_model=list[schemas.TransactionOut], tags=["transactions"])
def list_transactions(
    db: Db,
    portfolio_id: int | None = None,
    status: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
):
    query = select(models.Transaction)
    if portfolio_id is not None:
        query = query.where(models.Transaction.portfolio_id == portfolio_id)
    if status:
        query = query.where(models.Transaction.status == status)
    query = query.order_by(models.Transaction.trade_date.desc(), models.Transaction.id.desc())
    return db.scalars(query.limit(limit)).all()


@router.post(
    "/transactions",
    response_model=schemas.TransactionOut,
    status_code=201,
    tags=["transactions"],
    responses={200: {"description": "Idempotent replay of an earlier request"}},
)
def create_transaction(
    body: schemas.TransactionIn,
    db: Db,
    response: Response,
    idempotency_key: Annotated[str, Header(min_length=8, max_length=80)],
):
    txn, created = trading.create_transaction(
        db, idempotency_key=idempotency_key, **body.model_dump()
    )
    if not created:
        response.status_code = 200
    return txn


@router.post(
    "/transactions/{transaction_id}/settle",
    response_model=schemas.TransactionOut,
    tags=["transactions"],
)
def settle(transaction_id: int, db: Db):
    return trading.settle(db, transaction_id)


@router.post(
    "/transactions/{transaction_id}/cancel",
    response_model=schemas.TransactionOut,
    tags=["transactions"],
)
def cancel(transaction_id: int, db: Db):
    return trading.cancel(db, transaction_id)


@router.get("/fees", response_model=list[schemas.FeeOut], tags=["fees"])
def list_fees(db: Db):
    return db.scalars(select(models.FeeCharge).order_by(models.FeeCharge.id)).all()


@router.post("/fees/calculate", response_model=list[schemas.FeeOut], status_code=201, tags=["fees"])
def calculate_fees(body: schemas.FeeIn, db: Db):
    return fees.calculate_fees(db, body.period_start, body.period_end)


@router.get(
    "/reconciliation/datasets", response_model=list[schemas.DatasetOut], tags=["reconciliation"]
)
def datasets(db: Db):
    return db.scalars(
        select(models.CustodianStatement).order_by(models.CustodianStatement.dataset)
    ).all()


@router.post(
    "/reconciliation/runs",
    response_model=schemas.RunDetailOut,
    status_code=201,
    tags=["reconciliation"],
)
def run_reconciliation(body: schemas.ReconIn, db: Db):
    run = reconciliation.run_reconciliation(db, body.dataset)
    db.refresh(run)
    return run


@router.get("/reconciliation/runs", response_model=list[schemas.RunOut], tags=["reconciliation"])
def list_runs(db: Db):
    return db.scalars(select(models.ReconRun).order_by(models.ReconRun.id.desc()).limit(50)).all()


@router.get(
    "/reconciliation/runs/{run_id}",
    response_model=schemas.RunDetailOut,
    tags=["reconciliation"],
)
def get_run(run_id: int, db: Db):
    return _get(db, models.ReconRun, run_id, "Reconciliation run")


@router.get("/reconciliation/runs/{run_id}/exceptions.csv", tags=["reconciliation"])
def export_exceptions(run_id: int, db: Db):
    run = _get(db, models.ReconRun, run_id, "Reconciliation run")
    fields = [f for f in schemas.ExceptionOut.model_fields if f != "id"]
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(fields)
    for item in run.exceptions:
        writer.writerow([getattr(item, f) for f in fields])
    return Response(
        buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="recon-{run_id}.csv"'},
    )


@router.get("/qa/summary", tags=["qa"])
def qa_summary():
    """Results of the last `scripts/qa.py` run. Never synthesised."""
    path = Path(os.getenv("QA_RESULTS_PATH", QA_PATH))
    if not path.is_file():
        return {"available": False}
    return {"available": True, **json.loads(path.read_text(encoding="utf-8"))}


@router.get("/stats", tags=["system"])
def stats(db: Db):
    def count(model):
        return db.scalar(select(func.count(model.id)))

    return {
        "clients": count(models.Client),
        "funds": count(models.Fund),
        "transactions": count(models.Transaction),
    }

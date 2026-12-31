"""Read-side queries over the settled transaction ledger (the source of truth for units)."""

from datetime import date
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import NavRecord, Transaction

SIGNED_UNITS = case(
    (Transaction.type == "SUBSCRIPTION", Transaction.units), else_=-Transaction.units
)


def positions(session: Session, as_of: date | None = None) -> dict[tuple[int, int], Decimal]:
    query = (
        select(Transaction.portfolio_id, Transaction.fund_id, func.sum(SIGNED_UNITS))
        .where(Transaction.status == "SETTLED")
        .group_by(Transaction.portfolio_id, Transaction.fund_id)
    )
    if as_of:
        query = query.where(Transaction.trade_date <= as_of)
    return {(p, f): u for p, f, u in session.execute(query)}


def latest_nav(session: Session, fund_id: int, as_of: date | None = None) -> NavRecord | None:
    query = select(NavRecord).where(NavRecord.fund_id == fund_id)
    if as_of:
        query = query.where(NavRecord.nav_date <= as_of)
    return session.scalar(query.order_by(NavRecord.nav_date.desc()).limit(1))

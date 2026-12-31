"""Fund NAV publication.

NAV per unit = (gross assets - liabilities) / units outstanding, where units outstanding are
those from settled trades dated strictly before the NAV date (forward pricing: trades dealt at
today's NAV do not dilute today's calculation).
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import Conflict, DomainError, NotFound
from app.models import Fund, NavRecord, Transaction
from app.money import nav_price
from app.services.ledger import SIGNED_UNITS, latest_nav


def lock_fund(session: Session, fund_id: int) -> Fund:
    """Serialises NAV publication and trading for a fund."""
    fund = session.get(Fund, fund_id, with_for_update=True)
    if not fund:
        raise NotFound("Fund")
    return fund


def publish_nav(
    session: Session, fund_id: int, nav_date: date, gross_assets: Decimal, liabilities: Decimal
) -> NavRecord:
    fund = lock_fund(session, fund_id)
    previous = latest_nav(session, fund_id)
    if previous and nav_date <= previous.nav_date:
        raise Conflict("NAV_DATE_NOT_ALLOWED", f"NAV date must be after {previous.nav_date}")
    pending = session.scalar(
        select(func.count(Transaction.id)).where(
            Transaction.fund_id == fund_id,
            Transaction.status == "PENDING",
            Transaction.trade_date < nav_date,
        )
    )
    if pending:
        raise Conflict(
            "PENDING_TRADES", f"Settle or cancel {pending} earlier pending trade(s) first"
        )
    units = session.scalar(
        select(func.coalesce(func.sum(SIGNED_UNITS), 0)).where(
            Transaction.fund_id == fund_id,
            Transaction.status == "SETTLED",
            Transaction.trade_date < nav_date,
        )
    )
    if units == 0:
        if gross_assets or liabilities:
            raise DomainError(
                "NO_UNITS", "A fund with no units outstanding must report zero assets"
            )
        price = fund.initial_nav
    else:
        if gross_assets <= liabilities:
            raise DomainError("NEGATIVE_NAV", "Gross assets must exceed liabilities")
        price = nav_price((gross_assets - liabilities) / units)
        if price <= 0:
            raise DomainError("NEGATIVE_NAV", "NAV per unit rounds to zero")
    record = NavRecord(
        fund_id=fund_id,
        nav_date=nav_date,
        gross_assets=gross_assets,
        liabilities=liabilities,
        units_outstanding=units,
        nav_per_unit=price,
    )
    session.add(record)
    session.flush()
    return record

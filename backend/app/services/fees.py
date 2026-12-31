"""Management fees: ACT/365 Fixed on the daily market value of each position.

Value on day d = units from trades dated <= d x latest NAV on or before d (so weekends carry the
last NAV). Fees are reported as charges; they are not deducted from holdings or fund assets.
"""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import Conflict, DomainError
from app.models import FeeCharge, Fund, NavRecord, Transaction
from app.money import accrued_fee, money
from app.services.ledger import positions


def calculate_fees(session: Session, period_start: date, period_end: date) -> list[FeeCharge]:
    days = (period_end - period_start).days + 1
    if days < 1 or days > 366:
        raise DomainError("INVALID_PERIOD", "Period must be between 1 and 366 days")
    funds = {f.id: f for f in session.scalars(select(Fund).order_by(Fund.id).with_for_update())}
    if session.scalar(
        select(func.count(FeeCharge.id)).where(
            FeeCharge.period_start <= period_end, FeeCharge.period_end >= period_start
        )
    ):
        raise Conflict("FEES_ALREADY_CHARGED", "Period overlaps existing fee charges")
    if session.scalar(
        select(func.count(Transaction.id)).where(
            Transaction.status == "PENDING", Transaction.trade_date <= period_end
        )
    ):
        raise Conflict("PENDING_TRADES", "Settle or cancel pending trades in the period first")

    dates = [period_start + timedelta(n) for n in range(days)]
    daily_positions = {d: positions(session, d) for d in dates}
    keys = sorted({k for held in daily_positions.values() for k, u in held.items() if u > 0})

    prices: dict[int, dict[date, Decimal]] = {}
    for fund_id in {f for _, f in keys}:
        history = session.execute(
            select(NavRecord.nav_date, NavRecord.nav_per_unit)
            .where(NavRecord.fund_id == fund_id)
            .order_by(NavRecord.nav_date)
        ).all()
        if not history or history[-1].nav_date < period_end:
            raise Conflict(
                "NAV_NOT_AVAILABLE", f"{funds[fund_id].code} has no NAV up to {period_end}"
            )
        price, index, by_day = None, 0, {}
        for day in dates:
            while index < len(history) and history[index].nav_date <= day:
                price = history[index].nav_per_unit
                index += 1
            by_day[day] = price or Decimal(0)  # before launch nothing can be held
        prices[fund_id] = by_day

    charges = []
    for portfolio_id, fund_id in keys:
        values = [
            daily_positions[d].get((portfolio_id, fund_id), Decimal(0))
            * prices[fund_id].get(d, Decimal(0))
            for d in dates
        ]
        rate = funds[fund_id].management_fee_rate
        charges.append(
            FeeCharge(
                portfolio_id=portfolio_id,
                fund_id=fund_id,
                period_start=period_start,
                period_end=period_end,
                days=days,
                annual_rate=rate,
                average_value=money(sum(values, Decimal(0)) / days),
                fee_amount=accrued_fee(values, rate),
            )
        )
    session.add_all(charges)
    session.flush()
    return charges

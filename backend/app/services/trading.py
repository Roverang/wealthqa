"""Subscriptions and redemptions.

State machine: PENDING -> SETTLED | CANCELLED. Both outcomes are terminal.
Lock order is always fund, then portfolio, then transaction, to avoid deadlocks.
"""

import hashlib
import json
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import Conflict, DomainError, NotFound
from app.models import Holding, NavRecord, Portfolio, Transaction
from app.money import cost_released, redemption_amount, units_issued
from app.services.funds import lock_fund
from app.services.ledger import latest_nav


def _lock_portfolio(session: Session, portfolio_id: int) -> Portfolio:
    portfolio = session.get(Portfolio, portfolio_id, with_for_update=True)
    if not portfolio:
        raise NotFound("Portfolio")
    return portfolio


def _holding(session: Session, portfolio_id: int, fund_id: int) -> Holding | None:
    return session.scalar(
        select(Holding)
        .where(Holding.portfolio_id == portfolio_id, Holding.fund_id == fund_id)
        .with_for_update()
    )


def _fingerprint(payload: dict) -> str:
    canonical = {
        k: f"{v.normalize():f}" if isinstance(v, Decimal) else str(v) for k, v in payload.items()
    }
    return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()


def create_transaction(
    session: Session,
    *,
    idempotency_key: str,
    portfolio_id: int,
    fund_id: int,
    type: str,
    trade_date: date,
    amount: Decimal | None = None,
    units: Decimal | None = None,
    reference: str | None = None,
) -> tuple[Transaction, bool]:
    """Returns (transaction, created). Replaying a key with the same payload is a no-op."""
    request_hash = _fingerprint(
        dict(p=portfolio_id, f=fund_id, t=type, d=trade_date, a=amount, u=units)
    )
    fund = lock_fund(session, fund_id)
    portfolio = _lock_portfolio(session, portfolio_id)

    existing = session.scalar(
        select(Transaction).where(Transaction.idempotency_key == idempotency_key)
    )
    if existing:
        if existing.request_hash != request_hash:
            raise Conflict("IDEMPOTENCY_CONFLICT", "Key already used for a different request")
        return existing, False

    if portfolio.client.kyc_status != "VERIFIED":
        raise DomainError("KYC_NOT_VERIFIED", "Client is not KYC verified")
    nav = latest_nav(session, fund_id)
    if nav and trade_date <= nav.nav_date:
        raise DomainError("TRADE_DATE_PRICED", f"Trade date must be after {nav.nav_date}")

    if type == "SUBSCRIPTION":
        if amount is None or units is not None:
            raise DomainError("INVALID_INSTRUCTION", "A subscription takes an amount only")
        if fund.status != "ACTIVE":
            raise DomainError("FUND_CLOSED", "Fund is closed to subscriptions")
        if amount < fund.min_subscription:
            raise DomainError("BELOW_MINIMUM", f"Minimum subscription is {fund.min_subscription}")
    elif type == "REDEMPTION":
        if units is None or amount is not None:
            raise DomainError("INVALID_INSTRUCTION", "A redemption takes units only")
        holding = _holding(session, portfolio_id, fund_id)
        reserved = session.scalar(
            select(func.coalesce(func.sum(Transaction.units), 0)).where(
                Transaction.portfolio_id == portfolio_id,
                Transaction.fund_id == fund_id,
                Transaction.type == "REDEMPTION",
                Transaction.status == "PENDING",
            )
        )
        available = (holding.units if holding else Decimal(0)) - reserved
        if units > available:
            raise DomainError("INSUFFICIENT_HOLDINGS", f"Only {available} units are available")
    else:
        raise DomainError("INVALID_INSTRUCTION", "Unknown transaction type")

    txn = Transaction(
        reference=reference or f"TXN-{uuid.uuid4().hex[:12].upper()}",
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        portfolio_id=portfolio_id,
        fund_id=fund_id,
        type=type,
        trade_date=trade_date,
        amount=amount,
        units=units,
    )
    session.add(txn)
    try:
        session.flush()
    except IntegrityError as exc:  # same key raced in from another portfolio
        raise Conflict("IDEMPOTENCY_CONFLICT", "Key already used") from exc
    return txn, True


def _lock_pending(session: Session, transaction_id: int) -> Transaction:
    found = session.get(Transaction, transaction_id)
    if not found:
        raise NotFound("Transaction")
    lock_fund(session, found.fund_id)
    _lock_portfolio(session, found.portfolio_id)
    session.refresh(found, with_for_update=True)
    if found.status != "PENDING":
        raise Conflict("INVALID_STATE", f"Transaction is already {found.status}")
    return found


def settle(session: Session, transaction_id: int) -> Transaction:
    txn = _lock_pending(session, transaction_id)
    nav = session.scalar(
        select(NavRecord).where(
            NavRecord.fund_id == txn.fund_id, NavRecord.nav_date == txn.trade_date
        )
    )
    if not nav:
        raise Conflict("NAV_NOT_AVAILABLE", f"No NAV published for {txn.trade_date}")
    holding = _holding(session, txn.portfolio_id, txn.fund_id)
    if not holding:
        holding = Holding(
            portfolio_id=txn.portfolio_id,
            fund_id=txn.fund_id,
            units=Decimal(0),
            cost_basis=Decimal(0),
        )
        session.add(holding)

    if txn.type == "SUBSCRIPTION":
        txn.units = units_issued(txn.amount, nav.nav_per_unit)
        if txn.units <= 0:
            raise DomainError("ZERO_UNITS", "Amount is too small to buy any units")
        holding.units += txn.units
        holding.cost_basis += txn.amount
    else:
        if txn.units > holding.units:
            raise DomainError("INSUFFICIENT_HOLDINGS", f"Only {holding.units} units are held")
        txn.amount = redemption_amount(txn.units, nav.nav_per_unit)
        holding.cost_basis -= cost_released(holding.cost_basis, txn.units, holding.units)
        holding.units -= txn.units

    txn.nav_per_unit = nav.nav_per_unit
    txn.status = "SETTLED"
    txn.settled_at = datetime.now(UTC).replace(tzinfo=None)
    session.flush()
    return txn


def cancel(session: Session, transaction_id: int) -> Transaction:
    txn = _lock_pending(session, transaction_id)
    txn.status = "CANCELLED"
    session.flush()
    return txn

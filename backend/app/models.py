from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    MetaData,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

Money = Numeric(18, 2)
BigMoney = Numeric(20, 2)
Units = Numeric(20, 6)
Price = Numeric(18, 6)
Rate = Numeric(8, 6)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class Client(Base):
    __tablename__ = "clients"
    __table_args__ = (
        CheckConstraint("kyc_status IN ('PENDING','VERIFIED','REJECTED')", name="kyc_status"),
        CheckConstraint(
            "risk_profile IN ('CONSERVATIVE','BALANCED','GROWTH')", name="risk_profile"
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    client_code: Mapped[str] = mapped_column(String(40), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True)
    date_of_birth: Mapped[date]
    country: Mapped[str] = mapped_column(String(2))
    risk_profile: Mapped[str] = mapped_column(String(16))
    id_document_ref: Mapped[str] = mapped_column(String(32))
    kyc_status: Mapped[str] = mapped_column(String(10), default="PENDING")
    kyc_reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Fund(Base):
    __tablename__ = "funds"
    __table_args__ = (
        CheckConstraint(
            "management_fee_rate >= 0 AND management_fee_rate <= 0.05", name="fee_rate"
        ),
        CheckConstraint("min_subscription > 0", name="min_subscription"),
        CheckConstraint("initial_nav > 0", name="initial_nav"),
        CheckConstraint("status IN ('ACTIVE','CLOSED')", name="status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40))
    management_fee_rate: Mapped[Decimal] = mapped_column(Rate)
    min_subscription: Mapped[Decimal] = mapped_column(Money)
    initial_nav: Mapped[Decimal] = mapped_column(Price)
    status: Mapped[str] = mapped_column(String(8), default="ACTIVE")


class NavRecord(Base):
    __tablename__ = "nav_history"
    __table_args__ = (
        UniqueConstraint("fund_id", "nav_date"),
        CheckConstraint("nav_per_unit > 0", name="nav_positive"),
        CheckConstraint("gross_assets >= 0 AND liabilities >= 0", name="non_negative"),
        CheckConstraint("units_outstanding >= 0", name="units"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"))
    nav_date: Mapped[date]
    gross_assets: Mapped[Decimal] = mapped_column(BigMoney)
    liabilities: Mapped[Decimal] = mapped_column(BigMoney)
    units_outstanding: Mapped[Decimal] = mapped_column(Units)
    nav_per_unit: Mapped[Decimal] = mapped_column(Price)


class Portfolio(Base):
    __tablename__ = "portfolios"
    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    client: Mapped[Client] = relationship()


class Holding(Base):
    __tablename__ = "holdings"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "fund_id"),
        CheckConstraint("units >= 0", name="units"),
        CheckConstraint("cost_basis >= 0", name="cost_basis"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"))
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"))
    units: Mapped[Decimal] = mapped_column(Units)
    cost_basis: Mapped[Decimal] = mapped_column(Money)


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("type IN ('SUBSCRIPTION','REDEMPTION')", name="type"),
        CheckConstraint("status IN ('PENDING','SETTLED','CANCELLED')", name="status"),
        CheckConstraint("amount IS NULL OR amount > 0", name="amount_positive"),
        CheckConstraint("units IS NULL OR units > 0", name="units_positive"),
        CheckConstraint(
            "(type = 'SUBSCRIPTION' AND amount IS NOT NULL) OR "
            "(type = 'REDEMPTION' AND units IS NOT NULL)",
            name="instruction",
        ),
        CheckConstraint(
            "status <> 'SETTLED' OR (amount IS NOT NULL AND units IS NOT NULL "
            "AND nav_per_unit IS NOT NULL AND settled_at IS NOT NULL)",
            name="settled_complete",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(40), unique=True)
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), index=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), index=True)
    type: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(10), default="PENDING")
    trade_date: Mapped[date]
    amount: Mapped[Decimal | None] = mapped_column(Money)
    units: Mapped[Decimal | None] = mapped_column(Units)
    nav_per_unit: Mapped[Decimal | None] = mapped_column(Price)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    settled_at: Mapped[datetime | None]
    portfolio: Mapped[Portfolio] = relationship()
    fund: Mapped[Fund] = relationship()


class FeeCharge(Base):
    __tablename__ = "fee_charges"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "fund_id", "period_start", "period_end"),
        CheckConstraint("period_end >= period_start", name="period"),
        CheckConstraint("fee_amount >= 0", name="fee_amount"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"))
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"))
    period_start: Mapped[date]
    period_end: Mapped[date]
    days: Mapped[int]
    annual_rate: Mapped[Decimal] = mapped_column(Rate)
    average_value: Mapped[Decimal] = mapped_column(BigMoney)
    fee_amount: Mapped[Decimal] = mapped_column(Money)


class CustodianStatement(Base):
    __tablename__ = "custodian_statements"
    dataset: Mapped[str] = mapped_column(String(32), primary_key=True)
    statement_date: Mapped[date]
    description: Mapped[str] = mapped_column(String(200))


class CustodianTransaction(Base):
    """External records. Deliberately unconstrained on reference so duplicates can be detected."""

    __tablename__ = "custodian_transactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset: Mapped[str] = mapped_column(ForeignKey("custodian_statements.dataset"), index=True)
    reference: Mapped[str] = mapped_column(String(40))
    portfolio_code: Mapped[str] = mapped_column(String(40))
    fund_code: Mapped[str] = mapped_column(String(16))
    type: Mapped[str] = mapped_column(String(12))
    trade_date: Mapped[date]
    units: Mapped[Decimal] = mapped_column(Units)
    amount: Mapped[Decimal] = mapped_column(Money)


class CustodianHolding(Base):
    __tablename__ = "custodian_holdings"
    __table_args__ = (UniqueConstraint("dataset", "portfolio_code", "fund_code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset: Mapped[str] = mapped_column(ForeignKey("custodian_statements.dataset"))
    portfolio_code: Mapped[str] = mapped_column(String(40))
    fund_code: Mapped[str] = mapped_column(String(16))
    units: Mapped[Decimal] = mapped_column(Units)


class ReconRun(Base):
    __tablename__ = "recon_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset: Mapped[str] = mapped_column(ForeignKey("custodian_statements.dataset"))
    statement_date: Mapped[date]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    internal_count: Mapped[int]
    custodian_count: Mapped[int]
    matched_count: Mapped[int]
    exception_count: Mapped[int]
    exceptions: Mapped[list["ReconException"]] = relationship(
        order_by="ReconException.id", cascade="all, delete-orphan"
    )


class ReconException(Base):
    __tablename__ = "recon_exceptions"
    __table_args__ = (CheckConstraint("severity IN ('HIGH','MEDIUM')", name="severity"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("recon_runs.id", ondelete="CASCADE"), index=True)
    exception_type: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(8))
    reference: Mapped[str | None] = mapped_column(String(40))
    portfolio_code: Mapped[str | None] = mapped_column(String(40))
    fund_code: Mapped[str | None] = mapped_column(String(16))
    internal_value: Mapped[Decimal | None] = mapped_column(Numeric(20, 6))
    external_value: Mapped[Decimal | None] = mapped_column(Numeric(20, 6))
    difference: Mapped[Decimal | None] = mapped_column(Numeric(20, 6))
    detail: Mapped[str] = mapped_column(String(200))

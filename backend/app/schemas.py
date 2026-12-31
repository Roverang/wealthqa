from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
MoneyIn = Annotated[Decimal, Field(gt=0, max_digits=15, decimal_places=2)]
AssetsIn = Annotated[Decimal, Field(ge=0, max_digits=17, decimal_places=2)]
UnitsIn = Annotated[Decimal, Field(gt=0, max_digits=17, decimal_places=6)]


class In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ClientIn(In):
    full_name: Name
    email: Annotated[str, StringConstraints(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=160)]
    date_of_birth: date
    country: Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
    risk_profile: Literal["CONSERVATIVE", "BALANCED", "GROWTH"]
    id_document_ref: Annotated[str, StringConstraints(min_length=1, max_length=32)]


class ClientOut(Out):
    id: int
    client_code: str
    full_name: str
    email: str
    date_of_birth: date
    country: str
    risk_profile: str
    kyc_status: str
    kyc_reason: str | None


class FundIn(In):
    code: Annotated[str, StringConstraints(pattern=r"^[A-Z0-9-]{3,16}$")]
    name: Name
    category: Annotated[str, StringConstraints(min_length=2, max_length=40)]
    management_fee_rate: Annotated[Decimal, Field(ge=0, le=Decimal("0.05"), decimal_places=6)]
    min_subscription: MoneyIn
    initial_nav: Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=6)]


class FundOut(Out):
    id: int
    code: str
    name: str
    category: str
    management_fee_rate: Decimal
    min_subscription: Decimal
    initial_nav: Decimal
    status: str
    latest_nav: Decimal | None = None
    latest_nav_date: date | None = None


class NavIn(In):
    nav_date: date
    gross_assets: AssetsIn
    liabilities: AssetsIn = Decimal("0")


class NavOut(Out):
    fund_id: int
    nav_date: date
    gross_assets: Decimal
    liabilities: Decimal
    units_outstanding: Decimal
    nav_per_unit: Decimal


class PortfolioIn(In):
    client_id: int
    name: Name


class PortfolioOut(Out):
    id: int
    client_id: int
    code: str
    name: str


class PositionOut(Out):
    portfolio_id: int
    fund_id: int
    fund_code: str
    fund_name: str
    units: Decimal
    nav_per_unit: Decimal
    nav_date: date
    market_value: Decimal
    cost_basis: Decimal | None
    unrealised_gain: Decimal | None


class ValuationOut(Out):
    portfolio: PortfolioOut
    total_market_value: Decimal
    positions: list[PositionOut]


class FundValue(Out):
    fund_code: str
    market_value: Decimal


class PortfolioValue(Out):
    id: int
    code: str
    name: str
    client_name: str
    market_value: Decimal


class SummaryOut(Out):
    aum: Decimal
    valuation_date: date | None
    portfolio_count: int
    by_fund: list[FundValue]
    portfolios: list[PortfolioValue]


class TransactionIn(In):
    portfolio_id: int
    fund_id: int
    type: Literal["SUBSCRIPTION", "REDEMPTION"]
    trade_date: date
    amount: MoneyIn | None = None
    units: UnitsIn | None = None


class TransactionOut(Out):
    id: int
    reference: str
    portfolio_id: int
    fund_id: int
    type: str
    status: str
    trade_date: date
    amount: Decimal | None
    units: Decimal | None
    nav_per_unit: Decimal | None


class FeeIn(In):
    period_start: date
    period_end: date


class FeeOut(Out):
    id: int
    portfolio_id: int
    fund_id: int
    period_start: date
    period_end: date
    days: int
    annual_rate: Decimal
    average_value: Decimal
    fee_amount: Decimal


class ReconIn(In):
    dataset: Annotated[str, StringConstraints(min_length=1, max_length=32)]


class DatasetOut(Out):
    dataset: str
    statement_date: date
    description: str


class ExceptionOut(Out):
    id: int
    exception_type: str
    severity: str
    reference: str | None
    portfolio_code: str | None
    fund_code: str | None
    internal_value: Decimal | None
    external_value: Decimal | None
    difference: Decimal | None
    detail: str


class RunOut(Out):
    id: int
    dataset: str
    statement_date: date
    created_at: datetime
    internal_count: int
    custodian_count: int
    matched_count: int
    exception_count: int


class RunDetailOut(RunOut):
    exceptions: list[ExceptionOut]

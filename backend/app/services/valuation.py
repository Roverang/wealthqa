"""Portfolio valuation: units x latest NAV on or before the valuation date, rounded per holding."""

from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Fund, Holding, Portfolio
from app.money import money
from app.services.ledger import latest_nav, positions


def value_positions(session: Session, as_of: date | None = None) -> list[dict]:
    funds = {f.id: f for f in session.scalars(select(Fund))}
    navs = {fund_id: latest_nav(session, fund_id, as_of) for fund_id in funds}
    costs = {(h.portfolio_id, h.fund_id): h.cost_basis for h in session.scalars(select(Holding))}
    rows = []
    for (portfolio_id, fund_id), units in sorted(positions(session, as_of).items()):
        if units == 0:
            continue
        nav = navs[fund_id]
        market_value = money(units * nav.nav_per_unit)
        # Cost basis is tracked for the current position only, not for historical dates.
        cost = None if as_of else costs[(portfolio_id, fund_id)]
        rows.append(
            {
                "portfolio_id": portfolio_id,
                "fund_id": fund_id,
                "fund_code": funds[fund_id].code,
                "fund_name": funds[fund_id].name,
                "units": units,
                "nav_per_unit": nav.nav_per_unit,
                "nav_date": nav.nav_date,
                "market_value": market_value,
                "cost_basis": cost,
                "unrealised_gain": None if cost is None else market_value - cost,
            }
        )
    return rows


def dashboard_summary(session: Session, as_of: date | None = None) -> dict:
    rows = value_positions(session, as_of)
    by_fund: dict[str, Decimal] = defaultdict(Decimal)
    by_portfolio: dict[int, Decimal] = defaultdict(Decimal)
    for row in rows:
        by_fund[row["fund_code"]] += row["market_value"]
        by_portfolio[row["portfolio_id"]] += row["market_value"]
    portfolios = {p.id: p for p in session.scalars(select(Portfolio))}
    return {
        "aum": sum((r["market_value"] for r in rows), Decimal("0.00")),
        "valuation_date": max((r["nav_date"] for r in rows), default=None),
        "portfolio_count": len(portfolios),
        "by_fund": [{"fund_code": k, "market_value": v} for k, v in sorted(by_fund.items())],
        "portfolios": [
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "client_name": p.client.full_name,
                "market_value": by_portfolio.get(p.id, Decimal("0.00")),
            }
            for p in sorted(portfolios.values(), key=lambda p: p.id)
        ],
    }

"""Deterministic synthetic data. Trades and NAVs go through the real service functions.

python -m app.seed            seed an empty database (no-op otherwise)
python -m app.seed --reset    wipe and reseed
"""

import random
import sys
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import models
from app.db import SessionLocal
from app.money import MICRO, money
from app.services import fees, funds, onboarding, reconciliation, trading
from app.services.ledger import SIGNED_UNITS, positions

SEED = 42
START, END = date(2026, 7, 1), date(2026, 9, 30)
TODAY_FOR_KYC = date(2026, 9, 30)

FUNDS = [
    ("WQ-EQ", "Synthetic Global Equity Fund", "Equity", "0.012000", "5000.00", "100.000000", 0.009),
    (
        "WQ-FI",
        "Synthetic Investment Grade Bond Fund",
        "Fixed Income",
        "0.006000",
        "2500.00",
        "50.000000",
        0.0025,
    ),
    (
        "WQ-BAL",
        "Synthetic Balanced Fund",
        "Multi-Asset",
        "0.009000",
        "2500.00",
        "25.000000",
        0.0045,
    ),
    ("WQ-MM", "Synthetic Money Market Fund", "Cash", "0.002000", "1000.00", "10.000000", 0.0002),
]
NAMES = [
    "Aarav Testwell",
    "Bianca Mockford",
    "Chen Sampleton",
    "Dalia Fixture",
    "Emil Stubberg",
    "Farah Dummett",
    "Gustavo Specimen",
    "Hana Placeholder",
    "Ivan Synthé",
    "Jia Seedling",
    "Kofi Pending",
    "Lena Underage",
]

# Each entry: (dataset-independent) reference -> how the DEMO dataset is corrupted.
DEMO_BREAKS = {
    "TXN-SEED-0003": "amount",
    "TXN-SEED-0007": "units",
    "TXN-SEED-0011": "missing_in_custodian",
    "TXN-SEED-0015": "duplicate",
    "TXN-SEED-0019": "trade_date",
    "TXN-SEED-0023": "within_tolerance",  # negative control: 0.01 must NOT be reported
}


def business_days(start: date, end: date) -> list[date]:
    days = (start + timedelta(n) for n in range((end - start).days + 1))
    return [d for d in days if d.weekday() < 5]


def reset(session: Session) -> None:
    tables = ", ".join(t.name for t in models.Base.metadata.sorted_tables)
    session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


def _clients(session: Session) -> list[models.Portfolio]:
    portfolios = []
    for index, name in enumerate(NAMES):
        born = (
            date(2010, 5, 1) if name == "Lena Underage" else date(1960 + index * 3, 1 + index, 15)
        )
        client = onboarding.create_client(
            session,
            dict(
                full_name=name,
                email=f"{name.split()[0].lower()}@example.test",
                date_of_birth=born,
                country=["GB", "SG", "IN", "US", "AE"][index % 5],
                risk_profile=["CONSERVATIVE", "BALANCED", "GROWTH"][index % 3],
                id_document_ref=f"SYN-{10000000 + index}",
            ),
        )
        if name != "Kofi Pending":
            onboarding.run_kyc(session, client.id, TODAY_FOR_KYC)
        if client.kyc_status == "VERIFIED":
            portfolios.append(
                onboarding.create_portfolio(session, client.id, f"{name.split()[0]} Core")
            )
    return portfolios


def _trade(session, counter: list[int], **kwargs) -> models.Transaction:
    counter[0] += 1
    reference = f"TXN-SEED-{counter[0]:04d}"
    txn, _ = trading.create_transaction(
        session, reference=reference, idempotency_key=f"seed-{counter[0]:04d}", **kwargs
    )
    return txn


def _market(session: Session, rng: random.Random, portfolios: list) -> None:
    fund_rows = []
    for code, name, category, rate, minimum, initial, volatility in FUNDS:
        fund = models.Fund(
            code=code,
            name=name,
            category=category,
            management_fee_rate=Decimal(rate),
            min_subscription=Decimal(minimum),
            initial_nav=Decimal(initial),
        )
        session.add(fund)
        fund_rows.append((fund, volatility))
    session.flush()

    days = business_days(START, END)
    target = {fund.id: fund.initial_nav for fund, _ in fund_rows}
    counter = [0]
    for number, day in enumerate(days):
        pending = []
        if number == 0:  # opening subscriptions for every portfolio
            for i, portfolio in enumerate(portfolios):
                for fund, _ in (fund_rows[i % 4], fund_rows[(i + 1) % 4]):
                    pending.append(
                        _trade(
                            session,
                            counter,
                            portfolio_id=portfolio.id,
                            fund_id=fund.id,
                            type="SUBSCRIPTION",
                            trade_date=day,
                            amount=Decimal(rng.randrange(20, 250) * 1000),
                        )
                    )
        elif number % 6 == 0:
            held = positions(session)
            portfolio = portfolios[(number // 6) % len(portfolios)]
            fund = fund_rows[(number // 6) % 4][0]
            pending.append(
                _trade(
                    session,
                    counter,
                    portfolio_id=portfolio.id,
                    fund_id=fund.id,
                    type="SUBSCRIPTION",
                    trade_date=day,
                    amount=Decimal(rng.randrange(1000000, 5000000)) / 100,
                )
            )
            portfolio_id, fund_id = sorted(held)[(number // 6 * 5) % len(held)]
            pending.append(
                _trade(
                    session,
                    counter,
                    portfolio_id=portfolio_id,
                    fund_id=fund_id,
                    type="REDEMPTION",
                    trade_date=day,
                    units=(held[(portfolio_id, fund_id)] / 4).quantize(MICRO),
                )
            )

        for fund, volatility in fund_rows:
            move = Decimal(str(round(rng.gauss(0.0002, volatility), 6)))
            target[fund.id] = (target[fund.id] * (1 + move)).quantize(MICRO)
            units = session.scalar(
                select(func.coalesce(func.sum(SIGNED_UNITS), 0)).where(
                    models.Transaction.fund_id == fund.id,
                    models.Transaction.status == "SETTLED",
                    models.Transaction.trade_date < day,
                )
            )
            liabilities = money(units * target[fund.id] * Decimal("0.001"))
            gross = money(units * target[fund.id]) + liabilities
            funds.publish_nav(session, fund.id, day, gross, liabilities)

        for txn in pending:
            trading.settle(session, txn.id)

    # One open instruction for the live demo: publish a 2026-10-01 NAV, then settle it.
    _trade(
        session,
        counter,
        portfolio_id=portfolios[0].id,
        fund_id=fund_rows[0][0].id,
        type="SUBSCRIPTION",
        trade_date=date(2026, 10, 1),
        amount=Decimal("15000.00"),
    )


def _custodian(session: Session) -> None:
    session.add_all(
        [
            models.CustodianStatement(
                dataset="BASELINE",
                statement_date=END,
                description="Clean custodian statement; expect no breaks",
            ),
            models.CustodianStatement(
                dataset="DEMO_DISCREPANCY",
                statement_date=END,
                description="Copy of baseline with controlled breaks",
            ),
        ]
    )
    session.flush()
    settled = session.scalars(
        select(models.Transaction)
        .where(models.Transaction.status == "SETTLED")
        .order_by(models.Transaction.id)
    ).all()
    codes = {p.id: p.code for p in session.scalars(select(models.Portfolio))}
    fund_codes = {f.id: f.code for f in session.scalars(select(models.Fund))}
    held = sorted(positions(session, END).items())

    for dataset in ("BASELINE", "DEMO_DISCREPANCY"):
        demo = dataset == "DEMO_DISCREPANCY"
        for txn in settled:
            row = dict(
                dataset=dataset,
                reference=txn.reference,
                portfolio_code=codes[txn.portfolio_id],
                fund_code=fund_codes[txn.fund_id],
                type=txn.type,
                trade_date=txn.trade_date,
                units=txn.units,
                amount=txn.amount,
            )
            fault = DEMO_BREAKS.get(txn.reference) if demo else None
            if fault == "missing_in_custodian":
                continue
            if fault == "amount":
                row["amount"] += Decimal("125.50")
            elif fault == "units":
                row["units"] -= Decimal("1.000000")
            elif fault == "trade_date":
                row["trade_date"] += timedelta(1)
            elif fault == "within_tolerance":
                row["amount"] += Decimal("0.01")
            session.add(models.CustodianTransaction(**row))
            if fault == "duplicate":
                session.add(models.CustodianTransaction(**row))
        if demo:
            session.add(
                models.CustodianTransaction(
                    dataset=dataset,
                    reference="EXT-90001",
                    portfolio_code=codes[1],
                    fund_code="WQ-MM",
                    type="SUBSCRIPTION",
                    trade_date=END,
                    units=Decimal("500.000000"),
                    amount=Decimal("5000.00"),
                )
            )
        for index, ((portfolio_id, fund_id), units) in enumerate(held):
            if units == 0:
                continue
            if demo and index == 0:
                units += Decimal("10.000000")
            session.add(
                models.CustodianHolding(
                    dataset=dataset,
                    portfolio_code=codes[portfolio_id],
                    fund_code=fund_codes[fund_id],
                    units=units,
                )
            )
    session.flush()


def seed(session: Session) -> None:
    rng = random.Random(SEED)
    _market(session, rng, _clients(session))
    _custodian(session)
    # October trade is still pending, so charge fees for Q3 only.
    fees.calculate_fees(session, START, END)
    for dataset in ("BASELINE", "DEMO_DISCREPANCY"):
        reconciliation.run_reconciliation(session, dataset)


def main() -> None:
    with SessionLocal() as session, session.begin():
        if "--reset" in sys.argv:
            reset(session)
        elif session.scalar(select(func.count(models.Fund.id))):
            print("Database already seeded; use --reset to rebuild")
            return
        seed(session)
        print("Synthetic dataset loaded")


if __name__ == "__main__":
    main()

"""Independent verification of the financial outputs.

Deliberately imports nothing from the application and uses no SQL aggregation: it reads raw rows
and recomputes NAVs, dealing, positions, cost basis, fees and reconciliation breaks in Python.

    python scripts/verify.py [--database NAME]     exit code 1 on any disagreement
"""

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

import psycopg
from psycopg.rows import namedtuple_row

from common import LOCAL_DB, ROOT

CENT, MICRO, ZERO = Decimal("0.01"), Decimal("0.000001"), Decimal(0)


def half_up(value, step=CENT):
    return value.quantize(step, rounding=ROUND_HALF_UP)


def verify(connection) -> dict:
    def rows(query):
        return connection.execute(query).fetchall()

    checks, failures = Counter(), []

    def check(kind, actual, expected, what):
        checks[kind] += 1
        if actual != expected:
            failures.append(f"{kind}: {what}: system={actual} independent={expected}")

    portfolios = {r.id: r.code for r in rows("select * from portfolios")}
    funds = {r.id: r for r in rows("select * from funds")}
    navs = rows("select * from nav_history order by fund_id, nav_date")
    nav_on = {(n.fund_id, n.nav_date): n.nav_per_unit for n in navs}
    settled = rows("select * from transactions where status='SETTLED' order by settled_at, id")

    def signed(t):
        return t.units if t.type == "SUBSCRIPTION" else -t.units

    for n in navs:
        units = sum((signed(t) for t in settled
                     if t.fund_id == n.fund_id and t.trade_date < n.nav_date), ZERO)
        check("nav_units", n.units_outstanding, units, f"{funds[n.fund_id].code} {n.nav_date}")
        price = (funds[n.fund_id].initial_nav if units == 0
                 else half_up((n.gross_assets - n.liabilities) / units, MICRO))
        check("nav_price", n.nav_per_unit, price, f"{funds[n.fund_id].code} {n.nav_date}")

    units_held, cost = defaultdict(Decimal), defaultdict(Decimal)
    for t in settled:
        key, price = (t.portfolio_id, t.fund_id), nav_on[(t.fund_id, t.trade_date)]
        check("dealing_price", t.nav_per_unit, price, t.reference)
        if t.type == "SUBSCRIPTION":
            check("units_issued", t.units,
                  (t.amount / price).quantize(MICRO, rounding=ROUND_DOWN), t.reference)
            units_held[key] += t.units
            cost[key] += t.amount
        else:
            check("redemption_amount", t.amount, half_up(t.units * price), t.reference)
            released = (cost[key] if t.units == units_held[key]
                        else half_up(cost[key] * t.units / units_held[key]))
            cost[key] -= released
            units_held[key] -= t.units

    for h in rows("select * from holdings"):
        key = (h.portfolio_id, h.fund_id)
        what = f"{portfolios[h.portfolio_id]} {funds[h.fund_id].code}"
        check("holding_units", h.units, units_held[key], what)
        check("cost_basis", h.cost_basis, cost[key], what)

    for charge in rows("select * from fee_charges"):
        total, value_sum = ZERO, ZERO
        day = charge.period_start
        while day <= charge.period_end:
            units = sum((signed(t) for t in settled
                         if (t.portfolio_id, t.fund_id) == (charge.portfolio_id, charge.fund_id)
                         and t.trade_date <= day), ZERO)
            if units:
                last = max(d for f, d in nav_on if f == charge.fund_id and d <= day)
                value_sum += units * nav_on[(charge.fund_id, last)]
            day += timedelta(1)
        total = half_up(value_sum * funds[charge.fund_id].management_fee_rate / 365)
        check("management_fee", charge.fee_amount, total,
              f"{portfolios[charge.portfolio_id]} {funds[charge.fund_id].code}")

    aum = ZERO
    for (_, fund_id), units in units_held.items():
        if units:
            last = max(d for f, d in nav_on if f == fund_id)
            aum += half_up(units * nav_on[(fund_id, last)])

    reconciliation = {}
    for statement in rows("select * from custodian_statements order by dataset"):
        name, as_of = statement.dataset, statement.statement_date
        ledger = {t.reference: t for t in settled if t.trade_date <= as_of}
        external = defaultdict(list)
        for r in rows("select * from custodian_transactions order by id"):
            if r.dataset == name:
                external[r.reference].append(r)
        breaks = Counter()
        for ref, t in ledger.items():
            if ref not in external:
                breaks[("MISSING_IN_CUSTODIAN", ref)] += 1
                continue
            c = external[ref][0]
            if abs(c.amount - t.amount) > CENT:
                breaks[("AMOUNT_MISMATCH", ref)] += 1
            if abs(c.units - t.units) > MICRO:
                breaks[("UNITS_MISMATCH", ref)] += 1
            if c.trade_date != t.trade_date:
                breaks[("TRADE_DATE_MISMATCH", ref)] += 1
            if (c.type, c.portfolio_code, c.fund_code) != (
                    t.type, portfolios[t.portfolio_id], funds[t.fund_id].code):
                breaks[("ATTRIBUTE_MISMATCH", ref)] += 1
        for ref, found in external.items():
            if ref not in ledger:
                breaks[("MISSING_IN_LEDGER", ref)] += 1
            if len(found) > 1:
                breaks[("DUPLICATE_IN_CUSTODIAN", ref)] += 1
        positions = defaultdict(Decimal)
        for t in ledger.values():
            positions[(portfolios[t.portfolio_id], funds[t.fund_id].code)] += signed(t)
        theirs = {(r.portfolio_code, r.fund_code): r.units
                  for r in rows("select * from custodian_holdings") if r.dataset == name}
        for key in positions.keys() | theirs.keys():
            if abs(theirs.get(key, ZERO) - positions.get(key, ZERO)) > MICRO:
                breaks[("HOLDING_MISMATCH", "/".join(key))] += 1

        run = connection.execute(
            "select id from recon_runs where dataset=%s order by id desc limit 1", [name]
        ).fetchone()
        reported = Counter()
        for e in connection.execute(
                "select * from recon_exceptions where run_id=%s", [run.id]).fetchall():
            ref = e.reference or f"{e.portfolio_code}/{e.fund_code}"
            reported[(e.exception_type, ref)] += 1
        check("reconciliation", sorted(reported.elements()), sorted(breaks.elements()), name)
        reconciliation[name] = sum(breaks.values())

    return {"checks": dict(checks), "total_checks": sum(checks.values()), "failures": failures,
            "aum": str(aum), "reconciliation_breaks": reconciliation}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default="wealthqa")
    args = parser.parse_args()
    url = os.getenv("DATABASE_URL", LOCAL_DB + args.database).replace("+psycopg", "")
    with psycopg.connect(url, row_factory=namedtuple_row) as db:
        result = verify(db)
    (ROOT / "docs" / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    sys.exit(1 if result["failures"] or not result["total_checks"] else 0)

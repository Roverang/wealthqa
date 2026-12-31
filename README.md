# WealthQA

A **simulated** wealth management platform with an automated QA and financial data validation
framework around it. All clients, funds, prices, trades and custodian records are synthetic. There
is no authentication and no external integration, and it must not be used with real data.

![Reconciliation exceptions](docs/screenshots/06-reconciliation-exceptions.png)

## What it does

| Module | Behaviour |
|---|---|
| Onboarding and KYC | Rule-based, simulated: age 18+, restricted fictitious countries, `SYN-########` ID |
| Funds | Products with annual fee rate, minimum subscription and launch NAV |
| Portfolios | Holdings, valuation (current or `as_of`), cost basis, unrealised gain |
| Dealing | Subscriptions and redemptions: `PENDING -> SETTLED / CANCELLED`, idempotent |
| NAV | Published per fund and date from gross assets, liabilities and ledger units |
| Fees | Daily-accrual management fee per position |
| Reconciliation | Ledger vs custodian statement, plus an internal holdings integrity check |
| Exceptions | Stored per run, shown on the dashboard, exportable as CSV |

## Quick start

**Docker** (only Docker Desktop needed):

```bash
docker compose up --build
```

Dashboard <http://localhost:8080>, API docs <http://127.0.0.1:8000/docs>.
`docker compose down -v` removes the data.

**Without Docker** (Python 3.13, Node 22; PostgreSQL binaries are fetched by npm):

```bash
python scripts/dev.py
```

Dashboard <http://localhost:5173>, API docs <http://127.0.0.1:8000/docs>. Ctrl+C stops it.
Both modes use port 8000, so run one at a time.

## Architecture

```
React + TypeScript (Vite)  ->  FastAPI routes (app/api.py)
                                 -> services (onboarding, funds, trading, valuation,
                                              fees, reconciliation)
                                      -> SQLAlchemy models -> PostgreSQL (Alembic)
                                      -> sql/reconciliation/*.sql
scripts/verify.py  ->  PostgreSQL   (independent recomputation, imports no app code)
```

- One database transaction per request: commit on success, roll back on any error.
- Dealing and NAV publication lock the fund row, then the portfolio row, so concurrent requests
  cannot oversell or settle twice.
- Database constraints repeat the critical rules (non-negative holdings, complete settled trades,
  unique idempotency key and NAV date).
- The schema is created only by migrations; a test fails if models and migrations drift.

## Financial methodology

Single currency (USD). `Decimal` in Python, `NUMERIC` in PostgreSQL, strings in JSON.

| Quantity | Storage | Rounding |
|---|---|---|
| Money | `NUMERIC(18,2)` | half up |
| NAV per unit | `NUMERIC(18,6)` | half up |
| Units | `NUMERIC(20,6)` | down when issued |

- **NAV** = (gross assets − liabilities) / units outstanding. Units outstanding are settled trades
  dated *before* the NAV date. With no units, NAV is the launch price.
- **Forward pricing**: a trade date must be after the latest published NAV. A NAV cannot be
  published while earlier trades are pending.
- **Subscription**: units = amount / NAV, rounded down.
- **Redemption**: amount = units × NAV. Pending redemptions reserve units.
- **Cost basis**: average cost. A full redemption releases the entire basis.
- **Valuation**: units × latest NAV on or before the date, rounded per holding, then summed.
- **Management fee**: ACT/365 Fixed on each calendar day's position value (weekends use the last
  NAV), summed unrounded and rounded once. Fees are recorded, not deducted from holdings or NAV.

### Reconciliation rules

Tolerances: cash 0.01, units 0.000001 (a difference equal to the tolerance passes).

`MISSING_IN_CUSTODIAN`, `MISSING_IN_LEDGER`, `DUPLICATE_IN_CUSTODIAN`, `AMOUNT_MISMATCH`,
`UNITS_MISMATCH`, `TRADE_DATE_MISMATCH`, `ATTRIBUTE_MISMATCH`, `HOLDING_MISMATCH`,
`POSITION_INTEGRITY_BREAK`.

## Synthetic data

`app/seed.py` uses a fixed random seed and fixed dates (July to September 2026), and creates
trades and NAVs through the same services as the API. It loads two custodian datasets:

- `BASELINE`: a faithful copy of the ledger. Expected exceptions: 0.
- `DEMO_DISCREPANCY`: the same with seven controlled breaks, plus a 0.01 difference that must
  *not* be reported. Expected exceptions: 7.

One subscription dated 2026-10-01 is left pending for the demonstration.

## Demonstration

1. **Overview**: assets under management and the latest reconciliation per dataset.
2. **Funds & NAV**: chart, then *Publish* the pre-filled 2026-10-01 NAV for WQ-EQ.
3. **Transactions**: filter `PENDING`, *Settle* the subscription.
4. **Portfolios**: try to redeem 999999999 units and read the refusal.
5. **Reconciliation**: run `DEMO_DISCREPANCY` (7 breaks), export CSV, then `BASELINE` (0).
6. **QA results**: the last recorded test run (after `python scripts/qa.py`).

## Testing

After one run of `scripts/dev.py` (which installs dependencies):

```bash
python scripts/pg.py start
cd frontend
npx playwright install chromium
cd ..
python scripts/qa.py          # all gates; writes docs/TEST_REPORT.md
python scripts/pg.py stop
```

To use installed Microsoft Edge instead of downloading Chromium, set `PW_CHANNEL=msedge`
(PowerShell: `$env:PW_CHANNEL="msedge"`).

| Layer | Location |
|---|---|
| Unit (rounding, KYC boundaries) | `backend/tests/unit` |
| API, validation, and contract regression (`-m regression`) | `backend/tests/api` |
| Atomicity, concurrency, constraints, migrations, reconciliation | `backend/tests/integration` |
| Browser workflows | `frontend/e2e` |
| Postman collection (generated by `scripts/build_postman.py`) | `postman/` |
| Independent recomputation | `scripts/verify.py` |

Tests use their own databases (`wealthqa_test`, `wealthqa_e2e`). The Postman collection adds
records to whichever database the API points at.

CI (`.github/workflows/ci.yml`) runs `scripts/qa.py` and a Docker Compose smoke test.

Actual results: [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

## Known limitations

- No authentication, authorisation or audit trail.
- One currency; no holiday calendar, settlement lag (T+n), cut-off times or FX.
- No NAV correction or reversal of a settled trade.
- Fees are not deducted from fund assets; a fee period cannot overlap an earlier one.
- Custodian data is simulated; there is no file import.
- No pagination beyond a 500-row transaction limit, and no load testing.
- The screenshots and `docs/TEST_REPORT.md` come from a local Windows run.

## AI assistance

This project was built with the help of an AI coding assistant. The figures in the test report
are produced by `scripts/qa.py` from actual runs, and can be reproduced with the steps above.

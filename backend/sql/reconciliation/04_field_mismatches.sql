-- Compare each ledger entry with the first custodian row for its reference.
WITH external_rows AS (
    SELECT DISTINCT ON (reference) * FROM custodian_transactions
    WHERE dataset = :dataset ORDER BY reference, id
), matched AS (
    SELECT t.reference, p.code AS portfolio_code, f.code AS fund_code,
           t.type, t.trade_date, t.units, t.amount,
           c.portfolio_code AS c_portfolio, c.fund_code AS c_fund, c.type AS c_type,
           c.trade_date AS c_trade_date, c.units AS c_units, c.amount AS c_amount
    FROM transactions t
    JOIN portfolios p ON p.id = t.portfolio_id
    JOIN funds f ON f.id = t.fund_id
    JOIN external_rows c ON c.reference = t.reference
    WHERE t.status = 'SETTLED' AND t.trade_date <= :as_of
)
SELECT 'AMOUNT_MISMATCH' AS exception_type, 'HIGH' AS severity, reference, portfolio_code,
       fund_code, amount AS internal_value, c_amount AS external_value,
       c_amount - amount AS difference, 'Cash amount differs' AS detail
FROM matched WHERE ABS(c_amount - amount) > CAST(:amount_tolerance AS numeric)
UNION ALL
SELECT 'UNITS_MISMATCH', 'HIGH', reference, portfolio_code, fund_code, units, c_units,
       c_units - units, 'Unit quantity differs'
FROM matched WHERE ABS(c_units - units) > CAST(:units_tolerance AS numeric)
UNION ALL
SELECT 'TRADE_DATE_MISMATCH', 'MEDIUM', reference, portfolio_code, fund_code, NULL, NULL,
       (c_trade_date - trade_date)::numeric,
       'Ledger ' || trade_date || ', custodian ' || c_trade_date
FROM matched WHERE c_trade_date <> trade_date
UNION ALL
SELECT 'ATTRIBUTE_MISMATCH', 'HIGH', reference, portfolio_code, fund_code, NULL, NULL, NULL,
       'Custodian shows ' || c_type || ' ' || c_portfolio || ' ' || c_fund
FROM matched WHERE (c_type, c_portfolio, c_fund) <> (type, portfolio_code, fund_code)
ORDER BY 1, 3;

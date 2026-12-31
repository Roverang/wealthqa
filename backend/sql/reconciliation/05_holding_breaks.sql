-- Position reconciliation: ledger-derived units versus custodian positions.
WITH internal_positions AS (
    SELECT p.code AS portfolio_code, f.code AS fund_code,
           SUM(CASE WHEN t.type = 'SUBSCRIPTION' THEN t.units ELSE -t.units END) AS units
    FROM transactions t
    JOIN portfolios p ON p.id = t.portfolio_id
    JOIN funds f ON f.id = t.fund_id
    WHERE t.status = 'SETTLED' AND t.trade_date <= :as_of
    GROUP BY p.code, f.code
), external_positions AS (
    SELECT portfolio_code, fund_code, units FROM custodian_holdings WHERE dataset = :dataset
)
SELECT 'HOLDING_MISMATCH' AS exception_type, 'HIGH' AS severity, NULL::varchar AS reference,
       portfolio_code, fund_code,
       COALESCE(i.units, 0) AS internal_value, COALESCE(e.units, 0) AS external_value,
       COALESCE(e.units, 0) - COALESCE(i.units, 0) AS difference,
       'Position differs from custodian' AS detail
FROM internal_positions i
FULL OUTER JOIN external_positions e USING (portfolio_code, fund_code)
WHERE ABS(COALESCE(e.units, 0) - COALESCE(i.units, 0)) > CAST(:units_tolerance AS numeric)
ORDER BY portfolio_code, fund_code;

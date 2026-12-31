-- Internal control: the stored holdings table must equal the sum of the settled ledger.
WITH ledger AS (
    SELECT portfolio_id, fund_id,
           SUM(CASE WHEN type = 'SUBSCRIPTION' THEN units ELSE -units END) AS units
    FROM transactions WHERE status = 'SETTLED'
    GROUP BY portfolio_id, fund_id
)
SELECT 'POSITION_INTEGRITY_BREAK' AS exception_type, 'HIGH' AS severity,
       NULL::varchar AS reference, p.code AS portfolio_code, f.code AS fund_code,
       COALESCE(l.units, 0) AS internal_value, COALESCE(h.units, 0) AS external_value,
       COALESCE(h.units, 0) - COALESCE(l.units, 0) AS difference,
       'Stored holding differs from transaction ledger' AS detail
FROM ledger l
FULL OUTER JOIN holdings h USING (portfolio_id, fund_id)
JOIN portfolios p ON p.id = portfolio_id
JOIN funds f ON f.id = fund_id
WHERE COALESCE(h.units, 0) <> COALESCE(l.units, 0)
ORDER BY p.code, f.code;

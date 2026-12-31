-- On the custodian statement, unknown to (or not settled in) our ledger.
SELECT 'MISSING_IN_LEDGER' AS exception_type, 'HIGH' AS severity, c.reference,
       c.portfolio_code, c.fund_code,
       NULL::numeric AS internal_value, c.amount AS external_value, NULL::numeric AS difference,
       'Custodian transaction has no settled ledger entry' AS detail
FROM custodian_transactions c
WHERE c.dataset = :dataset
  AND NOT EXISTS (SELECT 1 FROM transactions t
                  WHERE t.reference = c.reference AND t.status = 'SETTLED'
                    AND t.trade_date <= :as_of)
ORDER BY c.reference;

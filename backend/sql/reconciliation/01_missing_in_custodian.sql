-- Settled in our ledger, absent from the custodian statement.
SELECT 'MISSING_IN_CUSTODIAN' AS exception_type, 'HIGH' AS severity, t.reference,
       p.code AS portfolio_code, f.code AS fund_code,
       t.amount AS internal_value, NULL::numeric AS external_value, NULL::numeric AS difference,
       'Settled transaction not on custodian statement' AS detail
FROM transactions t
JOIN portfolios p ON p.id = t.portfolio_id
JOIN funds f ON f.id = t.fund_id
WHERE t.status = 'SETTLED' AND t.trade_date <= :as_of
  AND NOT EXISTS (SELECT 1 FROM custodian_transactions c
                  WHERE c.dataset = :dataset AND c.reference = t.reference)
ORDER BY t.reference;

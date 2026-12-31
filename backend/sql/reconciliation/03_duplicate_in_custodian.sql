SELECT 'DUPLICATE_IN_CUSTODIAN' AS exception_type, 'HIGH' AS severity, c.reference,
       MIN(c.portfolio_code) AS portfolio_code, MIN(c.fund_code) AS fund_code,
       1::numeric AS internal_value, COUNT(*)::numeric AS external_value,
       (COUNT(*) - 1)::numeric AS difference,
       'Reference appears more than once on custodian statement' AS detail
FROM custodian_transactions c
WHERE c.dataset = :dataset
GROUP BY c.reference
HAVING COUNT(*) > 1
ORDER BY c.reference;

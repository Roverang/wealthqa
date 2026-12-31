import { useState } from "react";
import { request, useApi, type Dataset, type Run } from "../api";
import { Badge, Card, Notice, num, Stat, Table, useAction } from "../ui";

/** Units and positions carry 6 dp, record counts and day differences none, cash 2. */
function places(type: string): number {
  if (/UNITS|HOLDING|POSITION/.test(type)) return 6;
  return /DUPLICATE|TRADE_DATE/.test(type) ? 0 : 2;
}

export default function Reconciliation() {
  const datasets = useApi<Dataset[]>("/reconciliation/datasets");
  const [run, setRun] = useState<Run>();
  const action = useAction();

  const start = (dataset: string) => action.run(async () => {
    const result = await request<Run>("/reconciliation/runs", { dataset });
    setRun(result);
    return `Run ${result.id} finished with ${result.exception_count} exception(s)`;
  });

  return (
    <>
      <Card title="Custodian datasets">
        <Notice error={datasets.error ?? action.error} message={action.message} />
        <Table head={["Dataset", "Statement date", "Description", "Action"]}
               rows={(datasets.data ?? []).map((d) => ({
                 key: d.dataset,
                 cells: [d.dataset, d.statement_date, d.description,
                   <button disabled={action.busy} onClick={() => start(d.dataset)}>Reconcile {d.dataset}</button>],
               }))} />
      </Card>
      {run && (
        <>
          <div className="stats">
            <Stat label="Ledger transactions" value={run.internal_count} />
            <Stat label="Custodian records" value={run.custodian_count} />
            <Stat label="Matched" value={run.matched_count} />
            <Stat id="exception-count" label="Exceptions" value={run.exception_count} />
          </div>
          <Card title={`Exceptions — ${run.dataset}`}
                actions={<a href={`/api/reconciliation/runs/${run.id}/exceptions.csv`}>Export CSV</a>}>
            <Table head={["Type", "Severity", "Reference", "Portfolio", "Fund", "Ledger", "Custodian", "Difference", "Detail"]}
                   numeric={[5, 6, 7]} empty="No exceptions: ledger and custodian agree"
                   rows={run.exceptions.map((e) => ({
                     key: e.id,
                     cells: [e.exception_type, <Badge value={e.severity} />, e.reference, e.portfolio_code, e.fund_code,
                             num(e.internal_value, places(e.exception_type)), num(e.external_value, places(e.exception_type)),
                             num(e.difference, places(e.exception_type)), e.detail],
                   }))} />
          </Card>
        </>
      )}
    </>
  );
}

import { useState } from "react";
import { request, useApi, type Fund, type Portfolio, type Txn } from "../api";
import { Badge, Card, Notice, num, Table, useAction } from "../ui";

export default function Transactions() {
  const [status, setStatus] = useState("");
  const txns = useApi<Txn[]>(`/transactions${status ? `?status=${status}` : ""}`);
  const funds = useApi<Fund[]>("/funds");
  const portfolios = useApi<Portfolio[]>("/portfolios");
  const action = useAction();

  const act = (t: Txn, verb: "settle" | "cancel") => action.run(async () => {
    const result = await request<Txn>(`/transactions/${t.id}/${verb}`, {});
    txns.reload();
    return `${result.reference} is now ${result.status}`;
  });

  return (
    <Card title="Transaction history" actions={
      <label className="picker">
        Status
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All</option>
          {["PENDING", "SETTLED", "CANCELLED"].map((s) => <option key={s}>{s}</option>)}
        </select>
      </label>
    }>
      <Notice error={txns.error ?? action.error} message={action.message} />
      <Table head={["Reference", "Trade date", "Portfolio", "Fund", "Type", "Amount", "Units", "NAV", "Status", "Action"]}
             numeric={[5, 6, 7]}
             rows={(txns.data ?? []).map((t) => ({
               key: t.id,
               cells: [t.reference, t.trade_date,
                 portfolios.data?.find((p) => p.id === t.portfolio_id)?.code,
                 funds.data?.find((f) => f.id === t.fund_id)?.code,
                 t.type, num(t.amount), num(t.units, 6), num(t.nav_per_unit, 6), <Badge value={t.status} />,
                 t.status === "PENDING" && (
                   <span className="row">
                     <button onClick={() => act(t, "settle")}>Settle</button>
                     <button className="quiet" onClick={() => act(t, "cancel")}>Cancel</button>
                   </span>
                 )],
             }))} />
    </Card>
  );
}

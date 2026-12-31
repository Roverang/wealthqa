import { useState } from "react";
import { request, useApi, type Fee, type Fund, type Summary, type Txn, type Valuation } from "../api";
import { Card, Form, Notice, num, Stat, Table } from "../ui";

export function nextDay(date: string): string {
  const d = new Date(`${date}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}

export default function Portfolios() {
  const summary = useApi<Summary>("/dashboard/summary");
  const funds = useApi<Fund[]>("/funds");
  const fees = useApi<Fee[]>("/fees");
  const [selected, setSelected] = useState<number>();
  const id = selected ?? summary.data?.portfolios[0]?.id;
  const valuation = useApi<Valuation>(id ? `/portfolios/${id}/valuation` : null);
  const v = valuation.data;
  const fundCode = (fundId: number) => funds.data?.find((f) => f.id === fundId)?.code ?? fundId;
  const tradeDate = funds.data?.map((f) => f.latest_nav_date).filter(Boolean).sort().at(-1);

  return (
    <>
      <Notice error={summary.error ?? valuation.error} />
      <label className="picker">
        Portfolio
        <select value={id ?? ""} onChange={(e) => setSelected(Number(e.target.value))}>
          {summary.data?.portfolios.map((p) => (
            <option key={p.id} value={p.id}>{p.code} — {p.client_name}</option>
          ))}
        </select>
      </label>
      <div className="stats">
        <Stat id="portfolio-value" label="Market value (USD)" value={v ? num(v.total_market_value) : "…"} />
      </div>
      <Card title="Holdings and valuation">
        <Table head={["Fund", "Units", "NAV", "NAV date", "Market value", "Cost basis", "Unrealised gain"]}
               numeric={[1, 2, 4, 5, 6]} empty="No holdings yet"
               rows={(v?.positions ?? []).map((p) => ({
                 key: p.fund_code,
                 cells: [p.fund_code, num(p.units, 6), num(p.nav_per_unit, 6), p.nav_date,
                         num(p.market_value), num(p.cost_basis), num(p.unrealised_gain)],
               }))} />
      </Card>
      {id && funds.data && tradeDate && (
        <Card title="New instruction">
          <Form key={id} title="Trade" submit="Submit instruction"
                fields={[
                  { name: "type", label: "Type", options: [["SUBSCRIPTION", "Subscription"], ["REDEMPTION", "Redemption"]] },
                  { name: "fund_id", label: "Fund", options: funds.data.map((f) => [String(f.id), f.code]) },
                  { name: "trade_date", label: "Trade date", type: "date", value: nextDay(tradeDate) },
                  { name: "quantity", label: "Amount (USD) or units to redeem" },
                ]}
                onSubmit={async ({ type, fund_id, trade_date, quantity }) => {
                  const txn = await request<Txn>("/transactions", {
                    portfolio_id: id, fund_id: Number(fund_id), type, trade_date,
                    [type === "SUBSCRIPTION" ? "amount" : "units"]: quantity,
                  }, { "Idempotency-Key": crypto.randomUUID() });
                  return `${txn.reference} is PENDING until a NAV is published and it is settled`;
                }} />
        </Card>
      )}
      <Card title="Management fees">
        <Table head={["Fund", "Period", "Average value (USD)", "Fee (USD)"]} numeric={[2, 3]}
               empty="No fee charges for this portfolio"
               rows={(fees.data ?? []).filter((f) => f.portfolio_id === id).map((f) => ({
                 key: f.id,
                 cells: [fundCode(f.fund_id), `${f.period_start} to ${f.period_end}`,
                         num(f.average_value), num(f.fee_amount)],
               }))} />
      </Card>
    </>
  );
}

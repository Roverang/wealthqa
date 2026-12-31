import { useState } from "react";
import { request, useApi, type Fund, type Nav } from "../api";
import NavChart from "../NavChart";
import { Card, Form, Notice, num, Table } from "../ui";
import { nextDay } from "./Portfolios";

export default function Funds() {
  const funds = useApi<Fund[]>("/funds");
  const [selected, setSelected] = useState<number>();
  const fund = funds.data?.find((f) => f.id === selected) ?? funds.data?.[0];
  const history = useApi<Nav[]>(fund ? `/funds/${fund.id}/nav` : null);

  return (
    <>
      <Card title="Investment products">
        <Notice error={funds.error} />
        <Table head={["Code", "Name", "Category", "Annual fee rate", "Minimum (USD)", "Latest NAV", "NAV date"]}
               numeric={[3, 4, 5]}
               rows={(funds.data ?? []).map((f) => ({
                 key: f.id,
                 cells: [<button className="link" onClick={() => setSelected(f.id)}>{f.code}</button>,
                   f.name, f.category, num(f.management_fee_rate, 4), num(f.min_subscription),
                   num(f.latest_nav, 6), f.latest_nav_date],
               }))} />
      </Card>
      {fund && (
        <>
          <Card title={`NAV history — ${fund.code}`}>
            <NavChart history={history.data ?? []} />
            <Form key={`${fund.id}-${fund.latest_nav_date}`} title="Publish NAV" submit="Publish"
                  fields={[
                    { name: "nav_date", label: "NAV date", type: "date",
                      value: fund.latest_nav_date ? nextDay(fund.latest_nav_date) : "2026-01-01" },
                    { name: "gross_assets", label: "Gross assets (USD)", value: history.data?.at(-1)?.gross_assets },
                    { name: "liabilities", label: "Liabilities (USD)", value: history.data?.at(-1)?.liabilities ?? "0" },
                  ]}
                  onSubmit={async (values) => {
                    const nav = await request<Nav>(`/funds/${fund.id}/nav`, values);
                    funds.reload();
                    history.reload();
                    return `Published NAV ${nav.nav_per_unit} for ${nav.nav_date}`;
                  }} />
            <details>
              <summary>Table view (last 20 valuations)</summary>
              <Table head={["Date", "Gross assets", "Liabilities", "Units outstanding", "NAV per unit"]}
                     numeric={[1, 2, 3, 4]}
                     rows={(history.data ?? []).slice(-20).reverse().map((h) => ({
                       key: h.nav_date,
                       cells: [h.nav_date, num(h.gross_assets), num(h.liabilities),
                               num(h.units_outstanding, 6), num(h.nav_per_unit, 6)],
                     }))} />
            </details>
          </Card>
        </>
      )}
    </>
  );
}

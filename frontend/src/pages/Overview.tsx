import type { QaSummary, Run, Summary } from "../api";
import { useApi } from "../api";
import { Badge, Card, Notice, num, Stat, Table } from "../ui";

export default function Overview() {
  const summary = useApi<Summary>("/dashboard/summary");
  const runs = useApi<Run[]>("/reconciliation/runs");
  const qa = useApi<QaSummary>("/qa/summary");
  const s = summary.data;
  // Latest run per dataset (runs arrive newest first).
  const latest = (runs.data ?? []).filter((r, i, all) => all.findIndex((o) => o.dataset === r.dataset) === i);
  const suites = qa.data?.suites ?? [];

  return (
    <>
      <Notice error={summary.error} />
      <div className="stats">
        <Stat id="aum" label="Assets under management (USD)" value={s ? num(s.aum) : "…"}
              note={s?.valuation_date ? `NAV as of ${s.valuation_date}` : undefined} />
        <Stat label="Portfolios" value={s?.portfolio_count ?? "…"} />
        <Stat label="QA suites passing"
              value={qa.data?.available ? `${suites.filter((x) => x.status === "passed").length} / ${suites.length}` : "Not run"}
              note={qa.data?.generated_at ? `Last run ${qa.data.generated_at}` : undefined} />
      </div>
      <Card title="Assets by fund">
        <Table head={["Fund", "Market value (USD)"]} numeric={[1]}
               rows={(s?.by_fund ?? []).map((f) => ({ key: f.fund_code, cells: [f.fund_code, num(f.market_value)] }))} />
      </Card>
      <Card title="Portfolios">
        <Table head={["Portfolio", "Client", "Name", "Market value (USD)"]} numeric={[3]}
               rows={(s?.portfolios ?? []).map((p) => ({
                 key: p.id, cells: [p.code, p.client_name, p.name, num(p.market_value)],
               }))} />
      </Card>
      <Card title="Latest reconciliation by dataset">
        <Table head={["Dataset", "Statement date", "Matched", "Exceptions", "Status"]} numeric={[2, 3]}
               rows={latest.map((r) => ({
                 key: r.id,
                 cells: [r.dataset, r.statement_date, `${r.matched_count} / ${r.internal_count}`, r.exception_count,
                         <Badge value={r.exception_count ? "BREAKS" : "CLEAN"} />],
               }))} />
      </Card>
    </>
  );
}

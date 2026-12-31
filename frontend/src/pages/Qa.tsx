import { useApi, type QaSummary } from "../api";
import { Badge, Card, Notice, Stat, Table } from "../ui";

export default function Qa() {
  const { data, error } = useApi<QaSummary>("/qa/summary");
  return (
    <Card title="QA execution summary">
      <Notice error={error} />
      {data && !data.available && (
        <p className="empty">No results yet. Run <code>python scripts/qa.py</code> to execute the suites.</p>
      )}
      {data?.available && (
        <>
          <div className="stats">
            <Stat label="Last run (UTC)" value={data.generated_at} />
            <Stat label="Backend line coverage" value={data.coverage_percent == null ? "—" : `${data.coverage_percent}%`} />
          </div>
          <Table head={["Suite", "Status", "Passed", "Failed", "Skipped", "Seconds"]} numeric={[2, 3, 4, 5]}
                 rows={(data.suites ?? []).map((s) => ({
                   key: s.name,
                   cells: [s.name, <Badge value={s.status} />, s.passed ?? "—", s.failed ?? "—",
                           s.skipped ?? "—", s.duration_seconds],
                 }))} />
          <p className="note">Read from the last recorded run of scripts/qa.py; it is not re-executed by this page.</p>
        </>
      )}
    </Card>
  );
}

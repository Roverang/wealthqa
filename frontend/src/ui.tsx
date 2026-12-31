import { useState, type FormEvent, type ReactNode } from "react";

/** Format a decimal string without converting through floating point. */
export function num(value: string | null | undefined, places = 2): string {
  if (value == null) return "—";
  const negative = value.startsWith("-");
  const [whole, fraction = ""] = value.replace("-", "").split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const padded = fraction.padEnd(places, "0").slice(0, places);
  return `${negative ? "−" : ""}${grouped}${places ? "." + padded : ""}`;
}

export function Card({ title, actions, children }: { title: string; actions?: ReactNode; children: ReactNode }) {
  return (
    <section className="card">
      <header><h2>{title}</h2>{actions}</header>
      {children}
    </section>
  );
}

export function Stat({ label, value, note, id }: { label: string; value: ReactNode; note?: string; id?: string }) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong data-testid={id}>{value}</strong>
      {note && <small>{note}</small>}
    </div>
  );
}

const TONES: Record<string, string> = {
  VERIFIED: "good", SETTLED: "good", passed: "good", ACTIVE: "good", CLEAN: "good",
  PENDING: "warn", MEDIUM: "warn", "not run": "warn",
  REJECTED: "bad", HIGH: "bad", BREAKS: "bad", failed: "bad",
};

export function Badge({ value }: { value: string }) {
  return <span className={`badge ${TONES[value] ?? ""}`}>{value}</span>;
}

export function Table({ head, rows, numeric = [], empty = "No records" }: {
  head: string[]; rows: { key: string | number; cells: ReactNode[] }[]; numeric?: number[]; empty?: string;
}) {
  const align = (i: number) => (numeric.includes(i) ? "num" : undefined);
  return (
    <div className="scroll">
      <table>
        <thead><tr>{head.map((h, i) => <th key={h || i} className={align(i)}>{h}</th>)}</tr></thead>
        <tbody>
          {rows.map((r) => <tr key={r.key}>{r.cells.map((c, i) => <td key={i} className={align(i)}>{c}</td>)}</tr>)}
          {!rows.length && <tr><td colSpan={head.length} className="empty">{empty}</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

export function Notice({ error, message }: { error?: string; message?: string }) {
  if (error) return <p role="alert" className="notice bad">{error}</p>;
  return message ? <p role="status" className="notice good">{message}</p> : null;
}

/** Runs an action, showing its outcome. */
export function useAction() {
  const [state, setState] = useState<{ error?: string; message?: string }>({});
  const [busy, setBusy] = useState(false);
  async function run(action: () => Promise<string>) {
    setBusy(true);
    setState({});
    try {
      setState({ message: await action() });
    } catch (e) {
      setState({ error: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }
  return { ...state, busy, run };
}

export type Field = {
  name: string; label: string; type?: string; value?: string; options?: [string, string][];
};

export function Form({ title, fields, submit, onSubmit }: {
  title: string; fields: Field[]; submit: string;
  onSubmit: (values: Record<string, string>) => Promise<string>;
}) {
  const action = useAction();
  function handle(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
    void action.run(() => onSubmit(values));
  }
  return (
    <form aria-label={title} onSubmit={handle}>
      <h3>{title}</h3>
      <div className="fields">
        {fields.map((f) => (
          <label key={f.name}>
            {f.label}
            {f.options ? (
              <select name={f.name} defaultValue={f.value}>
                {f.options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
              </select>
            ) : (
              <input key={f.value} name={f.name} type={f.type ?? "text"} defaultValue={f.value} required />
            )}
          </label>
        ))}
        <button disabled={action.busy}>{submit}</button>
      </div>
      <Notice error={action.error} message={action.message} />
    </form>
  );
}

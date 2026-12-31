import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import Clients from "./pages/Clients";
import Funds from "./pages/Funds";
import Overview from "./pages/Overview";
import Portfolios from "./pages/Portfolios";
import Qa from "./pages/Qa";
import Reconciliation from "./pages/Reconciliation";
import Transactions from "./pages/Transactions";
import "./styles.css";

const PAGES = {
  overview: ["Overview", Overview],
  clients: ["Clients & KYC", Clients],
  funds: ["Funds & NAV", Funds],
  portfolios: ["Portfolios", Portfolios],
  transactions: ["Transactions", Transactions],
  reconciliation: ["Reconciliation", Reconciliation],
  qa: ["QA results", Qa],
} as const;

type Key = keyof typeof PAGES;
const current = (): Key => {
  const key = location.hash.slice(2);
  return key in PAGES ? (key as Key) : "overview";
};

function App() {
  const [page, setPage] = useState<Key>(current);
  useEffect(() => {
    const onChange = () => setPage(current());
    addEventListener("hashchange", onChange);
    return () => removeEventListener("hashchange", onChange);
  }, []);
  const [title, Page] = PAGES[page];
  return (
    <div className="shell">
      <aside>
        <div className="brand">WealthQA<small>Simulated platform</small></div>
        <nav>
          {Object.entries(PAGES).map(([key, [label]]) => (
            <a key={key} href={`#/${key}`} aria-current={key === page ? "page" : undefined}>{label}</a>
          ))}
        </nav>
      </aside>
      <main>
        <div className="banner">Synthetic data only. No real clients, trades or financial integrations.</div>
        <h1>{title}</h1>
        <Page />
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);

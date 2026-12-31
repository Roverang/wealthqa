import { useCallback, useEffect, useState } from "react";

// Money, units and NAV arrive as decimal strings and are never re-computed in the browser.
export type Client = {
  id: number; client_code: string; full_name: string; email: string; country: string;
  risk_profile: string; kyc_status: string; kyc_reason: string | null;
};
export type Fund = {
  id: number; code: string; name: string; category: string; management_fee_rate: string;
  min_subscription: string; status: string; latest_nav: string | null; latest_nav_date: string | null;
};
export type Nav = {
  nav_date: string; gross_assets: string; liabilities: string; units_outstanding: string; nav_per_unit: string;
};
export type Portfolio = { id: number; client_id: number; code: string; name: string };
export type Position = {
  fund_code: string; fund_name: string; units: string; nav_per_unit: string; nav_date: string;
  market_value: string; cost_basis: string | null; unrealised_gain: string | null;
};
export type Valuation = { total_market_value: string; positions: Position[] };
export type Summary = {
  aum: string; valuation_date: string | null; portfolio_count: number;
  by_fund: { fund_code: string; market_value: string }[];
  portfolios: { id: number; code: string; name: string; client_name: string; market_value: string }[];
};
export type Txn = {
  id: number; reference: string; portfolio_id: number; fund_id: number; type: string; status: string;
  trade_date: string; amount: string | null; units: string | null; nav_per_unit: string | null;
};
export type Fee = {
  id: number; portfolio_id: number; fund_id: number; period_start: string; period_end: string;
  average_value: string; fee_amount: string;
};
export type Dataset = { dataset: string; statement_date: string; description: string };
export type Break = {
  id: number; exception_type: string; severity: string; reference: string | null;
  portfolio_code: string | null; fund_code: string | null; internal_value: string | null;
  external_value: string | null; difference: string | null; detail: string;
};
export type Run = {
  id: number; dataset: string; statement_date: string; internal_count: number; custodian_count: number;
  matched_count: number; exception_count: number; exceptions: Break[];
};
export type QaSummary = {
  available: boolean; generated_at?: string;
  suites?: { name: string; status: string; passed: number | null; failed: number | null; skipped: number | null; duration_seconds: number }[];
  coverage_percent?: number | null;
};

export async function request<T>(path: string, body?: unknown, headers?: Record<string, string>): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = data?.error;
    const details = error?.details?.map((d: { field: string; message: string }) => `${d.field}: ${d.message}`);
    throw new Error(error ? [error.message, ...(details ?? [])].join(" — ") : `HTTP ${response.status}`);
  }
  return data as T;
}

export function useApi<T>(path: string | null) {
  const [state, setState] = useState<{ path: string; data?: T; error?: string }>();
  const [version, setVersion] = useState(0);
  useEffect(() => {
    if (!path) return;
    let live = true;
    request<T>(path).then(
      (data) => live && setState({ path, data }),
      (e: Error) => live && setState({ path, error: e.message }),
    );
    return () => { live = false; };
  }, [path, version]);
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const current = state?.path === path ? state : undefined;
  return { data: current?.data, error: current?.error, reload };
}

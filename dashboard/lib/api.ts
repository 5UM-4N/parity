const BASE = process.env.PARITY_API ?? "http://localhost:8077";
// set at build time to render a read-only site from exported JSON (scripts/export_static.py)
export const STATIC = process.env.STATIC_DATA;

export type Counts = {
  parity: number | null;
  match?: number;
  accepted?: number;
  mismatch?: number;
  flaky?: number;
  error?: number;
};

export type Summary = {
  parity: number | null;
  totals: Counts;
  groups: Record<string, Counts>;
  endpoints: Record<string, Counts>;
  noise?: { fields: Record<string, Record<string, string>> };
  error?: string;
};

export type Recording = {
  id: number;
  name: string;
  target: string;
  requests: number;
  created_at: string;
  latest_run?: number | null;
  parity?: number | null;
};

export type RunRow = {
  id: number;
  label: string;
  sides: string[];
  status: string;
  baseline_run: number | null;
  parity: number | null;
  created_at: string;
};

export type Run = Omit<RunRow, "parity"> & { recording_id: number; summary: Summary | null };

export type Diff = { kind: string; path: string; old: unknown; new: unknown };

export type Findings = {
  leaks: { endpoint: string; path: string; count: number }[];
  errors: { endpoint: string; count: number; sample: string }[];
  traces: { endpoint: string; sample: string }[];
};

export type Mismatch = { request_id: number; method: string; url: string; diffs: Diff[] };

export function fileFor(path: string): string {
  return decodeURIComponent(path).replace(/[^a-zA-Z0-9]+/g, "_").replace(/^_+|_+$/g, "") + ".json";
}

async function get<T>(path: string): Promise<T> {
  if (STATIC) {
    const { readFile } = await import("node:fs/promises");
    const { join } = await import("node:path");
    return JSON.parse(await readFile(join(STATIC, fileFor(path)), "utf8"));
  }
  const res = await fetch(`${BASE}${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return res.json();
}

export const api = {
  recordings: () => get<Recording[]>("/api/recordings"),
  runs: (name: string) => get<RunRow[]>(`/api/recordings/${encodeURIComponent(name)}/runs`),
  findings: (name: string) => get<Findings>(`/api/recordings/${encodeURIComponent(name)}/findings`),
  run: (id: number) => get<Run>(`/api/runs/${id}`),
  mismatches: (id: number, endpoint: string, limit = 5) =>
    get<Mismatch[]>(`/api/runs/${id}/mismatches?endpoint=${encodeURIComponent(endpoint)}&limit=${limit}`),
};

export function pct(v: number | null | undefined): string {
  return v == null ? "n/a" : `${(v * 100).toFixed(1)}%`;
}

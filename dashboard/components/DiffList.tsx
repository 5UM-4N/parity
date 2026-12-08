import type { Diff, Mismatch } from "@/lib/api";

const MAX = 1500;

function show(v: unknown): string {
  const s = typeof v === "string" ? v : JSON.stringify(v, null, 2);
  return s.length > MAX ? `${s.slice(0, MAX)}\n... ${s.length - MAX} more chars` : s;
}

function DiffRow({ d }: { d: Diff }) {
  return (
    <div>
      <div><code className="mid">{d.kind}</code> <code>{d.path}</code></div>
      <div className="cols" style={{ marginTop: 6 }}>
        <div><div className="muted">old</div><pre>{show(d.old)}</pre></div>
        <div><div className="muted">new</div><pre>{show(d.new)}</pre></div>
      </div>
    </div>
  );
}

export default function DiffList({ rows }: { rows: Mismatch[] }) {
  if (!rows.length) return <p className="muted">No mismatches for this endpoint.</p>;
  return (
    <>
      {rows.map((m) => (
        <div className="diff" key={m.request_id}>
          <div><b>#{m.request_id}</b> <code>{m.method} {m.url}</code> <span className="muted">{m.diffs.length} diffs</span></div>
          {m.diffs.map((d, i) => <DiffRow key={i} d={d} />)}
        </div>
      ))}
    </>
  );
}

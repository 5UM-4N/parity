import Link from "next/link";
import DiffList from "@/components/DiffList";
import ParityBar from "@/components/ParityBar";
import { connection } from "next/server";
import { api, type Counts, pct, STATIC } from "@/lib/api";

export async function generateStaticParams() {
  if (!STATIC) return [];
  const runs = await Promise.all((await api.recordings()).map((r) => api.runs(r.name)));
  return runs.flat().map((r) => ({ id: String(r.id) }));
}

const anchor = (ep: string) => `diffs-${ep.replace(/[^a-zA-Z0-9]+/g, "-")}`;

function CountsTable({ rows, link }: { rows: Record<string, Counts>; link?: (name: string) => string }) {
  return (
    <table>
      <thead>
        <tr>
          <th>name</th><th>parity</th><th className="num">match</th><th className="num">accepted</th>
          <th className="num">mismatch</th><th className="num">flaky</th><th className="num">error</th>
        </tr>
      </thead>
      <tbody>
        {Object.entries(rows).map(([name, c]) => (
          <tr key={name}>
            <td>{link && c.mismatch ? <Link href={link(name)}><code>{name}</code></Link> : <code>{name}</code>}</td>
            <td><ParityBar value={c.parity} /></td>
            <td className="num">{c.match ?? 0}</td>
            <td className="num">{c.accepted ?? 0}</td>
            <td className="num">{c.mismatch ?? 0}</td>
            <td className="num">{c.flaky ?? 0}</td>
            <td className="num">{c.error ?? 0}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default async function RunPage({ params }: { params: Promise<{ id: string }> }) {
  if (!STATIC) await connection();
  const id = Number((await params).id);
  const run = await api.run(id);
  const s = run.summary;
  const broken = Object.entries(s?.endpoints ?? {}).filter(([, c]) => c.mismatch).map(([ep]) => ep);
  const diffs = await Promise.all(broken.map((ep) => api.mismatches(id, ep)));
  const href = (ep: string) => `#${anchor(ep)}`;

  return (
    <>
      <h1>Run #{run.id} <span className="muted">{run.label}</span></h1>
      <p className="muted">
        {run.sides.join(" + ")} · {run.status}
        {run.baseline_run && <> · noise from baseline <Link href={`/runs/${run.baseline_run}`}>#{run.baseline_run}</Link></>}
      </p>
      {!s ? (
        <p>No results yet.</p>
      ) : s.error ? (
        <p className="bad">{s.error}</p>
      ) : (
        <>
          <p style={{ fontSize: 28, margin: "12px 0" }}>{pct(s.parity)}</p>
          <h2>Groups</h2>
          <CountsTable rows={s.groups} />
          <h2>Endpoints</h2>
          <p className="muted">Click an endpoint with mismatches to see its diffs.</p>
          <CountsTable rows={s.endpoints} link={href} />
          {broken.map((ep, i) => (
            <section id={anchor(ep)} key={ep}>
              <h2>Diffs for <code>{ep}</code> <span className="muted">(first {diffs[i].length})</span></h2>
              <DiffList rows={diffs[i]} />
            </section>
          ))}
        </>
      )}
    </>
  );
}

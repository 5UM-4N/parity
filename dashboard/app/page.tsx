import Link from "next/link";
import { connection } from "next/server";
import ParityBar from "@/components/ParityBar";
import { api, STATIC, type Recording } from "@/lib/api";

export default async function Home() {
  if (!STATIC) await connection();
  const recordings = await api.recordings();
  const targets = new Map<string, Recording[]>();
  for (const r of recordings) targets.set(r.target, [...(targets.get(r.target) ?? []), r]);
  return (
    <>
      <h1>Recordings</h1>
      <p className="muted">Real traffic captured from each old service, with the latest parity of its port.</p>
      {[...targets].map(([target, recs]) => (
        <section key={target} aria-label={target}>
          <h2>{target}</h2>
          <table>
            <thead>
              <tr><th>name</th><th className="num">requests</th><th>latest parity</th><th>recorded</th></tr>
            </thead>
            <tbody>
              {recs.map((r) => (
                <tr key={r.id}>
                  <td><Link href={`/recordings/${encodeURIComponent(r.name)}`}>{r.name}</Link></td>
                  <td className="num">{r.requests}</td>
                  <td>
                    {r.latest_run == null ? <span className="muted">no replay yet</span> : (
                      <Link href={`/runs/${r.latest_run}`}><ParityBar value={r.parity} /></Link>
                    )}
                  </td>
                  <td className="muted">{new Date(r.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ))}
    </>
  );
}

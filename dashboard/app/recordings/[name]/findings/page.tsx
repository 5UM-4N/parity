import Link from "next/link";
import { connection } from "next/server";
import { api, STATIC } from "@/lib/api";

export async function generateStaticParams() {
  return STATIC ? (await api.recordings()).map((r) => ({ name: r.name })) : [];
}

function Empty({ show }: { show: boolean }) {
  return show ? <p className="muted">None found.</p> : null;
}

export default async function Findings({ params }: { params: Promise<{ name: string }> }) {
  if (!STATIC) await connection();
  const name = decodeURIComponent((await params).name);
  const f = await api.findings(name);
  return (
    <>
      <p><Link href={`/recordings/${encodeURIComponent(name)}`}>← {name}</Link></p>
      <h1>Findings</h1>
      <p className="muted">Problems in the old service, found in its recorded responses.</p>

      <h2>Sensitive fields in responses</h2>
      <Empty show={!f.leaks.length} />
      {f.leaks.length > 0 && (
        <table>
          <thead><tr><th>endpoint</th><th>field</th><th className="num">responses</th></tr></thead>
          <tbody>
            {f.leaks.map((x) => (
              <tr key={x.endpoint + x.path}>
                <td><code>{x.endpoint}</code></td>
                <td className="bad"><code>{x.path}</code></td>
                <td className="num">{x.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>Server errors (5xx)</h2>
      <Empty show={!f.errors.length} />
      {f.errors.length > 0 && (
        <table>
          <thead><tr><th>endpoint</th><th className="num">responses</th><th>example</th></tr></thead>
          <tbody>
            {f.errors.map((x) => (
              <tr key={x.endpoint}>
                <td><code>{x.endpoint}</code></td>
                <td className="num">{x.count}</td>
                <td className="muted"><code>{x.sample}</code></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>Stack traces or source paths</h2>
      <Empty show={!f.traces.length} />
      {f.traces.length > 0 && (
        <ul>
          {f.traces.map((x) => (
            <li key={x.endpoint}><code>{x.endpoint}</code>: <code className="muted">{x.sample}</code></li>
          ))}
        </ul>
      )}
    </>
  );
}

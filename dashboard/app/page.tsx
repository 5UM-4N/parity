import Link from "next/link";
import { connection } from "next/server";
import { api, STATIC } from "@/lib/api";

export default async function Home() {
  if (!STATIC) await connection();
  const recordings = await api.recordings();
  return (
    <>
      <h1>Recordings</h1>
      <p className="muted">Real traffic captured from the old service.</p>
      <table>
        <thead>
          <tr><th>name</th><th>target</th><th className="num">requests</th><th>recorded</th></tr>
        </thead>
        <tbody>
          {recordings.map((r) => (
            <tr key={r.id}>
              <td><Link href={`/recordings/${encodeURIComponent(r.name)}`}>{r.name}</Link></td>
              <td>{r.target}</td>
              <td className="num">{r.requests}</td>
              <td className="muted">{new Date(r.created_at).toLocaleString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

import Link from "next/link";
import ParityBar from "@/components/ParityBar";
import ParityChart from "@/components/ParityChart";
import ReplayButton from "@/components/ReplayButton";
import { connection } from "next/server";
import { api, STATIC } from "@/lib/api";

export async function generateStaticParams() {
  return STATIC ? (await api.recordings()).map((r) => ({ name: r.name })) : [];
}

export default async function Recording({ params }: { params: Promise<{ name: string }> }) {
  if (!STATIC) await connection();
  const name = decodeURIComponent((await params).name);
  const runs = await api.runs(name);
  return (
    <>
      <h1>{name}</h1>
      <p className="muted">{runs.length} runs. Baselines replay old twice to learn noise; the rest replay new.</p>
      <p><Link href={`/recordings/${encodeURIComponent(name)}/findings`}>Findings in the old service →</Link></p>
      {!STATIC && <ReplayButton recording={name} />}
      <h2>Parity over runs</h2>
      <ParityChart runs={runs} />
      <h2>Runs</h2>
      <table>
        <thead>
          <tr><th>run</th><th>kind</th><th>label</th><th>status</th><th>parity</th><th>started</th></tr>
        </thead>
        <tbody>
          {[...runs].reverse().map((r) => (
            <tr key={r.id}>
              <td><Link href={`/runs/${r.id}`}>#{r.id}</Link></td>
              <td>{r.sides.includes("old2") ? "baseline" : "candidate"}</td>
              <td>{r.label}</td>
              <td className={r.status === "failed" ? "bad" : r.status === "running" ? "mid" : ""}>{r.status}</td>
              <td><ParityBar value={r.parity} /></td>
              <td className="muted">{new Date(r.created_at).toLocaleString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

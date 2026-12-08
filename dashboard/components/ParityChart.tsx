import type { RunRow } from "@/lib/api";

const W = 640;
const H = 160;
const PAD = 28;

export default function ParityChart({ runs }: { runs: RunRow[] }) {
  const points = runs.filter((r) => r.parity != null && r.sides.includes("new"));
  if (points.length < 2) return <p className="muted">Needs two finished runs to draw a trend.</p>;
  const x = (i: number) => PAD + (i * (W - 2 * PAD)) / (points.length - 1);
  const y = (v: number) => H - PAD - v * (H - 2 * PAD);
  const line = points.map((r, i) => `${i ? "L" : "M"}${x(i)},${y(r.parity!)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ maxWidth: W }} role="img" aria-label="parity per run">
      {[0, 0.5, 1].map((v) => (
        <g key={v}>
          <line x1={PAD} x2={W - PAD} y1={y(v)} y2={y(v)} stroke="var(--line)" />
          <text x={4} y={y(v) + 4} fontSize="10" fill="var(--muted)">{v * 100}%</text>
        </g>
      ))}
      <path d={line} fill="none" stroke="var(--fg)" strokeWidth="1.5" />
      {points.map((r, i) => (
        <circle key={r.id} cx={x(i)} cy={y(r.parity!)} r="3" fill="var(--fg)">
          <title>{`run ${r.id} ${r.label}: ${(r.parity! * 100).toFixed(1)}%`}</title>
        </circle>
      ))}
    </svg>
  );
}

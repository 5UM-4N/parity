import { pct } from "@/lib/api";

export function tone(v: number | null | undefined): string {
  if (v == null) return "muted";
  if (v >= 0.999) return "good";
  return v >= 0.5 ? "mid" : "bad";
}

export default function ParityBar({ value }: { value: number | null | undefined }) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
      <span className="bar">
        <span style={{ width: `${(value ?? 0) * 100}%`, background: `var(--${tone(value) === "muted" ? "bar" : tone(value)})` }} />
      </span>
      <span className={tone(value)} style={{ minWidth: 48, textAlign: "right" }}>{pct(value)}</span>
    </span>
  );
}

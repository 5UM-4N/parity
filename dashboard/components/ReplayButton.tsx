"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

export default function ReplayButton({ recording }: { recording: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  async function queue() {
    setBusy(true);
    setMsg("");
    const res = await fetch(`/api/recordings/${encodeURIComponent(recording)}/replays`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ label: "dashboard" }),
    });
    const body = await res.json();
    setBusy(false);
    if (!res.ok) return setMsg(body.detail ?? `failed (${res.status})`);
    setMsg(`queued run ${body.run}`);
    router.refresh();
  }

  return (
    <span style={{ display: "inline-flex", gap: 10, alignItems: "center" }}>
      <button onClick={queue} disabled={busy}>{busy ? "queueing..." : "Replay against new"}</button>
      {msg && <span className="muted">{msg}</span>}
    </span>
  );
}

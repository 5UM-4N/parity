import { createServer } from "node:http";

const counts = (match, mismatch) => ({ parity: match / (match + mismatch), match, mismatch });
const t = "2026-12-01T10:00:00Z";

const routes = {
  "/api/recordings": [
    { id: 3, name: "g1", target: "gotify", requests: 43, created_at: t, latest_run: null, parity: null },
    { id: 1, name: "rw1", target: "realworld", requests: 1986, created_at: t, latest_run: 2, parity: 0.922 },
  ],
  "/api/recordings/rw1/runs": [
    { id: 1, label: "baseline", sides: ["old", "old2"], status: "done", baseline_run: null, parity: 1, created_at: t },
    { id: 2, label: "agent", sides: ["new"], status: "done", baseline_run: 1, parity: 0.922, created_at: t },
  ],
  "/api/runs/2": {
    id: 2, label: "agent", sides: ["new"], status: "done", baseline_run: 1, recording_id: 1, created_at: t,
    summary: {
      parity: 0.922, totals: counts(106, 9),
      groups: { tags: counts(106, 9) },
      endpoints: { "GET /api/tags": counts(106, 9) },
    },
  },
  "/api/runs/2/mismatches": [
    { request_id: 198, method: "GET", url: "/api/tags", diffs: [{ kind: "value", path: "$.tags[0]", old: "fresh", new: "history" }] },
  ],
  "/api/recordings/rw1/findings": {
    leaks: [{ endpoint: "POST /api/articles/:slug/favorite", path: "$.article.favoritedBy[*].password", count: 78 }],
    errors: [],
    traces: [],
  },
};

createServer((req, res) => {
  const body = routes[new URL(req.url, "http://x").pathname];
  res.writeHead(body ? 200 : 404, { "content-type": "application/json" });
  res.end(JSON.stringify(body ?? { detail: "not found" }));
}).listen(Number(process.env.PORT ?? 8078));

# 2-minute demo script

Setup before recording: old service on :3101 (`make old`), `make api`, `make worker`,
dashboard on :3200, recording `rw1` and runs #15 and #24 present. Terminal font large.

| Time | Screen | Say |
|---|---|---|
| 0:00–0:15 | README top | "AI can port a backend in minutes. Parity proves the port behaves the same, using real traffic." |
| 0:15–0:35 | Terminal: `parity record --name demo --sessions 10` | "A Go proxy records real sessions against the old Node.js service: every request and response, in order." |
| 0:35–0:50 | Terminal: `parity baseline --recording demo` → 100% | "First, old against itself. Timestamps and tokens differ, Parity learns that noise. Result: 100%, zero false alarms." |
| 0:50–1:10 | `.parity/agent-*-claude.log` scrolling, or the trace JSONL | "A Claude agent ports one group at a time. It reads the old code, writes FastAPI, replays, reads the diffs, fixes. Four groups cost a dollar thirty-four." |
| 1:10–1:30 | Dashboard: runs page, trend 24.8% → 96.7% → 100% | "Every run is scored per endpoint. Here it climbs to 100%." |
| 1:30–1:45 | Dashboard: diff viewer on a favorite request | "The last gaps weren't porting bugs: the old service leaked other users' password hashes. A human accepted not porting that." |
| 1:45–2:00 | Findings page, then README results table | "So Parity doesn't just check a port, it audits the original. Code and numbers in the repo." |

Tips: record at 1080p, cut waits in editing, no music needed.

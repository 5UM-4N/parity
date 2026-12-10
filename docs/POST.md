# What I learned making an AI prove its own port

AI can rewrite a backend in another language in minutes. The hard part is trusting it.
"The tests pass" only means the tests the AI saw pass. So I built **Parity**: it records
real traffic from the old service, lets a Claude agent write the new one, then replays the
same traffic against both and compares every response.

The target: the RealWorld "Conduit" API, Express + Prisma (Node.js), ported to FastAPI
(Python). 90 simulated user sessions, 1,986 requests, 19 endpoints.

## The numbers

- **100% parity**: 1,921 identical responses + 65 differences a human reviewed and accepted
- **$1.34** of Claude API cost to port four endpoint groups, about 6 minutes
- **0 false alarms** when the old service is compared with itself
- A deliberately broken copy: **4 of 4** broken endpoints caught, nothing else flagged

## Five things I learned

**1. The verifier matters more than the agent.**
Before any agent ran, I replayed the old service against itself. Timestamps, tokens and
ids all differ between runs. If Parity can't say "old equals old", it can't judge anything
else. It learns that noise per endpoint and JSON path, but still checks its shape: a noisy
date must still be a date.

**2. Agents will claim success. Measure, don't ask.**
I tried a free local 8B model first. It wrote broken code (made-up imports, a router it
never registered), then said "100% match". Parity measured 0%. The number in the report
comes from the replay, never from the model.

**3. Close the shortcuts.**
An agent that sees recorded responses can paste them into code and "match". Every file
the agent writes is checked for fingerprints of recorded values and rejected if it has
any. The list of accepted differences lives in a file the agent can't edit.

**4. Porting finds bugs in the original.**
The old service returned other users' **password hashes** in favorite responses, and
leaked server file paths in errors. A faithful port would copy that. Parity flags it, and
a human decides: here, accept the difference and don't port the leak.

**5. "Identical" depends on the database too.**
A second recording showed the tag list at 0%. The tags were right but in a different
order. The old query sorted by count with no tie-break. Postgres picks a plan from table
statistics, and those refresh at random times. One `ANALYZE` after each reset made it
repeatable (94% → 99.8%). The last 0.2% is order the old service never defined.

## Stack

Go (recording proxy, replayer) · Python (diff, noise learning, agent loop) · Claude API
tool use · Postgres · FastAPI · Next.js dashboard · GitHub Actions

---

**LinkedIn version (short):**

AI can port a backend in minutes. Can you prove it behaves the same?

I built Parity. It records real API traffic, lets a Claude agent write the new service,
then replays every request against both and diffs the responses.

Node.js → Python port of the RealWorld API:
✅ 100% parity over 1,986 requests
✅ $1.34 of agent cost
✅ 0 false alarms; a deliberately broken copy caught on exactly the broken endpoints
🔍 found password hashes leaking in the original service

Biggest lesson: a free local model said "100% match". Parity measured 0%. Measure, don't ask.

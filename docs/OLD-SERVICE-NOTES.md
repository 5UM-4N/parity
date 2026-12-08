# Old service notes (found by hand)

Things noticed while hand-porting `users` and `profiles` and reading diffs. `FINDINGS.md`
is generated from the recording; this file is not.

| # | what | why it matters | port decision |
|---|------|----------------|---------------|
| 1 | `POST /api/users` returns the internal `id` in the user object | leaks a sequential id; not in the RealWorld spec | copied for parity; flag upstream |
| 2 | Bad bodies echo raw JS errors: `{bad` gives the JSON parser message, `{"user": null}` gives `Cannot destructure property 'email' ...` | leaks internals; text is V8-specific | destructure message copied where the recording hits it; parser text not copied |
| 3 | `GET /api/articles?limit=abc` returns 200 with the default page | invalid input silently accepted | copied |
| 4 | Following an unknown user returns 500 with the Prisma error, including a server file path | should be 404; leaks paths and ORM details | status copied; good `accept` candidate |
| 5 | Tags with equal counts come back in no fixed order | output depends on DB plan | noise model treats `$.tags` as order-insensitive |
| 6 | `favoritedBy` in favorite responses includes password hashes | serious leak (see FINDINGS.md) | copying it keeps parity; fixing it needs an `accept` rule |

Rule of thumb used: **copy the behaviour first, reach 100%, then fix bugs one at a time
with an `accept` entry that says why.** A port that changes behaviour and fixes bugs in the
same step can't prove either.

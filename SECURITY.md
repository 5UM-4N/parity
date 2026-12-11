# Security

Please don't open a public issue for a security problem. Report it privately with
[GitHub's private vulnerability reporting](https://github.com/ThiruvarankanM/parity/security/advisories/new).
You'll get a reply within a week.

Things worth reporting:
- a way for recorded traffic, secrets or API keys to leak out of the store or the dashboard
- a way for the agent to escape its workspace or run commands it shouldn't
- redaction missing data it claims to remove

Parity records real traffic. Use `redact:` (see [docs/USING.md](docs/USING.md)) before
recording production data, and keep the store private.

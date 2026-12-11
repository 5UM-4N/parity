import hashlib
import hmac
import json
import os
import re
from urllib.parse import parse_qsl, urlencode, urlsplit

from psycopg.types.json import Jsonb

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
CARD = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")
KEEP_HEADERS = {"authorization", "cookie", "set-cookie", "content-type", "content-length"}


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


# Same input -> same fake inside one recording, so a signup and the later login still match.
class Redactor:
    def __init__(self, rules: dict, key: bytes | None = None):
        self.key = key or os.environ.get("PARITY_REDACT_KEY", "").encode() or os.urandom(16)
        self.emails = rules.get("emails", True)
        self.cards = rules.get("cards", True)
        self.fields = {f.lower() for f in rules.get("fields", [])}
        self.patterns = [re.compile(p) for p in rules.get("patterns", [])]

    def _h(self, s: str) -> str:
        return hmac.new(self.key, s.encode(), hashlib.sha256).hexdigest()

    def _email(self, m):
        v = m.group()
        return v if v.endswith("@example.com") else f"user-{self._h(v)[:10]}@example.com"

    def _card(self, m):
        digits = re.sub(r"\D", "", m.group())
        if not luhn_ok(digits):
            return m.group()
        body = "4" + "".join(str(int(c, 16) % 10) for c in self._h(digits))[: len(digits) - 2]
        return next(body + c for c in "0123456789" if luhn_ok(body + c))

    def text(self, s: str) -> str:
        if self.emails:
            s = EMAIL.sub(self._email, s)
        if self.cards:
            s = CARD.sub(self._card, s)
        for p in self.patterns:
            s = p.sub(lambda m: f"redacted-{self._h(m.group())[:10]}", s)
        return s

    def _field(self, k: str, v):
        if k.lower() in self.fields and isinstance(v, str):
            return f"redacted-{self._h(v)[:10]}"
        return self._walk(v)

    def _walk(self, v):
        if isinstance(v, dict):
            return {k: self._field(k, x) for k, x in v.items()}
        if isinstance(v, list):
            return [self._walk(x) for x in v]
        return self.text(v) if isinstance(v, str) else v

    def _pairs(self, qs: str) -> str:
        return urlencode([(k, self._field(k, v)) for k, v in parse_qsl(qs, keep_blank_values=True)])

    def body(self, raw: bytes, content_type: str = "") -> bytes:
        try:
            s = raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw
        if not s:
            return raw
        try:
            return json.dumps(self._walk(json.loads(s)), separators=(",", ":")).encode()
        except ValueError:
            pass
        if "x-www-form-urlencoded" in content_type.lower():
            return self._pairs(s).encode()
        return self.text(s).encode()

    def url(self, u: str) -> str:
        parts = urlsplit(u)
        q = f"?{self._pairs(parts.query)}" if parts.query else ""
        return self.text(parts.path) + q

    def headers(self, h: dict) -> dict:
        return {k: v if k.lower() in KEEP_HEADERS else self.text(v) for k, v in h.items()}


def recording(conn, rec: int, r: Redactor) -> int:
    rows = conn.execute(
        "SELECT id, url, headers, body, resp_headers, resp_body FROM requests "
        "WHERE recording_id = %s", (rec,)).fetchall()
    changed = []
    for row in rows:
        h, rh = row["headers"], row["resp_headers"]
        new = (r.url(row["url"]), r.headers(h),
               r.body(bytes(row["body"]), h.get("content-type", "")),
               r.headers(rh), r.body(bytes(row["resp_body"]), rh.get("content-type", "")))
        old = (row["url"], h, bytes(row["body"]), rh, bytes(row["resp_body"]))
        if new != old:
            changed.append((*new, row["id"]))
    with conn.cursor() as cur:
        cur.executemany(
            "UPDATE requests SET url = %s, headers = %s, body = %s, resp_headers = %s, "
            "resp_body = %s WHERE id = %s",
            [(u, Jsonb(h), b, Jsonb(rh), rb, i) for u, h, b, rh, rb, i in changed])
    return len(changed)

import base64
import json
import re
from dataclasses import dataclass, field

_JWT = re.compile(r"^[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}$")
_TIME_CLAIMS = {"iat", "exp", "nbf"}


@dataclass
class Response:
    status: int
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""


@dataclass
class Normalized:
    status: int
    headers: dict[str, str]
    body: object  # parsed JSON, or text when the body is not JSON
    is_json: bool


def normalize(resp: Response, keep_headers: list[str]) -> Normalized:
    headers = {k.lower(): v for k, v in resp.headers.items()}
    kept = {h: headers[h] for h in (k.lower() for k in keep_headers) if h in headers}
    body, is_json = parse_body(resp.body)
    if is_json:
        body = _walk(body)
    return Normalized(resp.status, kept, body, is_json)


def parse_body(raw: bytes) -> tuple[object, bool]:
    if not raw:
        return None, False
    text = raw.decode("utf-8", errors="replace")
    try:
        return json.loads(text), True
    except ValueError:
        return text, False


def decode_jwt(token: str) -> dict | None:
    """Returns the token's claims minus time claims, so tokens for the same user compare equal."""
    if not _JWT.match(token):
        return None
    try:
        header, payload = (_b64(p) for p in token.split(".")[:2])
    except ValueError:
        return None
    if not isinstance(header, dict) or "alg" not in header or not isinstance(payload, dict):
        return None
    claims = {k: v for k, v in payload.items() if k not in _TIME_CLAIMS}
    return {"$jwt": {"alg": header["alg"], "claims": claims}}


def _b64(part: str):
    raw = base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))
    return json.loads(raw)


def _walk(value):
    if isinstance(value, dict):
        return {k: _walk(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_walk(v) for v in value]
    if isinstance(value, str):
        return decode_jwt(value) or value
    return value

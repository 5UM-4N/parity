import base64
import gzip
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from html.parser import HTMLParser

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
    body: object  # a tree (JSON, HTML, XML, text lines, binary digest), or a plain string
    structured: bool


def normalize(resp: Response, keep_headers: list[str]) -> Normalized:
    headers = {k.lower(): v for k, v in resp.headers.items()}
    kept = {h: headers[h] for h in (k.lower() for k in keep_headers) if h in headers}
    if headers.get("content-type", "").startswith("application/grpc"):
        return Normalized(resp.status, kept, grpc_tree(resp.body, headers), True)
    if headers.get("content-type", "").startswith("text/event-stream"):
        return Normalized(resp.status, kept, sse_tree(resp.body), True)
    body, is_json = parse_body(resp.body)
    if is_json and resp.status == 101 and isinstance(body, list):
        return Normalized(resp.status, kept, {"$ws": [_ws_msg(m) for m in body]}, True)
    if is_json:
        return Normalized(resp.status, kept, _walk(body), True)
    body = tree(resp.body, headers.get("content-type", ""))
    return Normalized(resp.status, kept, body, isinstance(body, dict))


BINARY = ("image/", "audio/", "video/", "font/", "application/octet-stream", "application/pdf",
          "application/zip", "application/gzip", "application/grpc", "application/protobuf")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source",
        "track", "wbr"}


# turns a non-JSON body into something the differ can walk path by path
def tree(raw: bytes, content_type: str):
    if not raw:
        return None
    ct = content_type.lower()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = None
    if text is None or ct.startswith(BINARY):
        return {"$binary": {"size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()[:16]}}
    head = text.lstrip()[:15].lower()
    if "html" in ct or head.startswith(("<!doctype html", "<html")):
        return html_tree(text)
    if "xml" in ct or head.startswith("<?xml"):
        try:
            return xml_tree(ET.fromstring(raw))
        except ET.ParseError:
            pass
    lines = text.splitlines()
    return {"$text": lines} if len(lines) > 1 else text


def _maybe_json(text: str):
    try:
        return _walk(json.loads(text))
    except ValueError:
        return text


def _ws_msg(m):
    if isinstance(m, dict) and m.get("type") == "text":
        return {"text": _maybe_json(m.get("data", ""))}
    return m


def sse_tree(raw: bytes) -> dict:
    events = []
    for block in re.split(r"\r?\n\r?\n", raw.decode("utf-8", errors="replace")):
        ev, data = {}, []
        for line in block.splitlines():
            if not line or line.startswith(":"):
                continue
            k, _, v = line.partition(":")
            v = v[1:] if v.startswith(" ") else v
            if k == "data":
                data.append(v)
            elif k in ("event", "id", "retry"):
                ev[k] = v
        if data:
            ev["data"] = _maybe_json("\n".join(data))
        if ev:
            events.append(ev)
    return {"$events": events}


def grpc_tree(raw: bytes, headers: dict) -> dict:
    out = {k: headers[f"grpc-{k}"] for k in ("status", "message") if f"grpc-{k}" in headers}
    msgs, i = [], 0
    while i + 5 <= len(raw):
        n = int.from_bytes(raw[i + 1:i + 5], "big")
        msg = raw[i + 5:i + 5 + n]
        if raw[i] == 1:
            msg = gzip.decompress(msg)
        msgs.append(_proto_or_digest(msg))
        i += 5 + n
    if msgs:
        out["messages"] = msgs
    return {"$grpc": out}


def _proto_or_digest(b: bytes):
    try:
        return proto_tree(b)
    except (ValueError, IndexError):
        return {"$binary": {"size": len(b), "sha256": hashlib.sha256(b).hexdigest()[:16]}}


def _varint(b: bytes, i: int) -> tuple[int, int]:
    n = shift = 0
    while True:
        c = b[i]
        i += 1
        n |= (c & 0x7F) << shift
        shift += 7
        if c < 0x80:
            return n, i


# protobuf without its .proto: field numbers as keys, nested messages guessed
def proto_tree(b: bytes, depth: int = 0) -> dict:
    out: dict[str, list] = {}
    i = 0
    while i < len(b):
        key, i = _varint(b, i)
        num, wire = key >> 3, key & 7
        if num == 0:
            raise ValueError("field 0")
        if wire == 0:
            v, i = _varint(b, i)
        elif wire in (1, 5):
            size = 8 if wire == 1 else 4
            v, i = int.from_bytes(b[i:i + size], "little"), i + size
        elif wire == 2:
            n, i = _varint(b, i)
            v, i = _bytes_field(b[i:i + n], depth), i + n
        else:
            raise ValueError(f"wire type {wire}")
        if i > len(b):
            raise ValueError("truncated")
        out.setdefault(str(num), []).append(v)
    return {k: v[0] if len(v) == 1 else v for k, v in out.items()}


def _bytes_field(raw: bytes, depth: int):
    try:
        text = raw.decode("utf-8")
        if text.isprintable():
            return text
    except UnicodeDecodeError:
        pass
    if depth < 8 and raw:
        try:
            return proto_tree(raw, depth + 1)
        except (ValueError, IndexError):
            pass
    return raw.hex()


def _node(tag: str, attrs: dict, children: list) -> dict:
    body = {"@" + k: v for k, v in attrs.items()}
    if children:
        body["#"] = children
    return {tag: body}


def _text(s: str | None) -> str:
    return " ".join((s or "").split())


def xml_tree(el) -> dict:
    kids = [_text(el.text)] if _text(el.text) else []
    for child in el:
        kids.append(xml_tree(child))
        if _text(child.tail):
            kids.append(_text(child.tail))
    attrs = {k.rsplit("}", 1)[-1]: v for k, v in el.attrib.items()}
    return _node(el.tag.rsplit("}", 1)[-1], attrs, kids)


class _HTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root: list = []
        self.stack: list[tuple[str, list]] = [("", self.root)]

    def handle_starttag(self, tag, attrs):
        kids: list = []
        self.stack[-1][1].append((tag, dict((k, v or "") for k, v in attrs), kids))
        if tag not in VOID:
            self.stack.append((tag, kids))

    def handle_startendtag(self, tag, attrs):
        self.stack[-1][1].append((tag, dict((k, v or "") for k, v in attrs), []))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if _text(data):
            self.stack[-1][1].append(_text(data))


def _build(item):
    if isinstance(item, str):
        return item
    tag, attrs, kids = item
    return _node(tag, attrs, [_build(k) for k in kids])


def html_tree(text: str) -> dict:
    p = _HTML()
    p.feed(text)
    p.close()
    nodes = [_build(n) for n in p.root]
    return nodes[0] if len(nodes) == 1 and isinstance(nodes[0], dict) else {"#": nodes}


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

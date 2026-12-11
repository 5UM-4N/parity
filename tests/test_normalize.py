import base64
import json

from parity.normalize import Response, decode_jwt, normalize, parse_body


def _jwt(payload: dict) -> str:
    def enc(obj):
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()

    return f"{enc({'alg': 'HS256', 'typ': 'JWT'})}.{enc(payload)}.c2lnbmF0dXJlLXBhcnQ"


def test_jwt_time_claims_dropped():
    a = decode_jwt(_jwt({"user": {"id": 1}, "iat": 100, "exp": 200}))
    b = decode_jwt(_jwt({"user": {"id": 1}, "iat": 101, "exp": 201}))
    assert a == b == {"$jwt": {"alg": "HS256", "claims": {"user": {"id": 1}}}}
    assert decode_jwt(_jwt({"user": {"id": 2}})) != a


def test_not_a_jwt():
    assert decode_jwt("hello") is None
    assert decode_jwt("aaaaaaaaa.bbbbbbbbb.ccccccccc") is None


def test_normalize_json_body_and_headers():
    token = _jwt({"user": {"id": 1}, "iat": 5})
    resp = Response(
        200,
        {"Content-Type": "application/json", "Date": "now"},
        json.dumps({"user": {"token": token}}).encode(),
    )
    n = normalize(resp, ["content-type", "x-missing"])
    assert n.headers == {"content-type": "application/json"}
    assert n.structured
    assert n.body["user"]["token"]["$jwt"]["claims"] == {"user": {"id": 1}}


def test_parse_body_non_json_and_empty():
    assert parse_body(b"") == (None, False)
    assert parse_body(b"Not Found") == ("Not Found", False)
    assert parse_body(b'"str"') == ("str", True)


def test_html_becomes_tree():
    html = (b"<!DOCTYPE html><html><body><p class=a>Hi <b>you</b></p><br><input name=q>"
            b"</body></html>")
    n = normalize(Response(200, {"Content-Type": "text/html"}, html), [])
    assert n.structured
    assert n.body == {"html": {"#": [{"body": {"#": [
        {"p": {"@class": "a", "#": ["Hi", {"b": {"#": ["you"]}}]}},
        {"br": {}}, {"input": {"@name": "q"}}]}}]}}


def test_unclosed_html_tags_do_not_swallow_siblings():
    n = normalize(Response(200, {"content-type": "text/html"}, b"<ul><li>a<li>b</ul><p>c"), [])
    assert n.body["#"][1] == {"p": {"#": ["c"]}}


def test_soap_xml_drops_namespaces():
    xml = (b'<?xml version="1.0"?><soap:Envelope xmlns:soap="http://s"><soap:Body>'
           b'<r id="1">ok</r></soap:Body></soap:Envelope>')
    n = normalize(Response(200, {"content-type": "text/xml"}, xml), [])
    assert n.body == {"Envelope": {"#": [{"Body": {"#": [{"r": {"@id": "1", "#": ["ok"]}}]}}]}}


def test_text_lines_and_binary():
    n = normalize(Response(200, {}, b"a\nb"), [])
    assert n.body == {"$text": ["a", "b"]}
    n = normalize(Response(200, {"content-type": "image/png"}, b"\x89PNG"), [])
    assert n.body["$binary"]["size"] == 4
    assert normalize(Response(404, {}, b"Not Found"), []).body == "Not Found"


def test_grpc_frames_decode_without_proto():
    # message {1: 150, 2: "hi", 3: {1: 1}, 4: [7, 8]}
    msg = bytes([0x08, 0x96, 0x01, 0x12, 2]) + b"hi" + bytes([0x1A, 2, 0x08, 1, 0x20, 7, 0x20, 8])
    frame = b"\x00" + len(msg).to_bytes(4, "big") + msg
    h = {"content-type": "application/grpc", "grpc-status": "0"}
    n = normalize(Response(200, h, frame), [])
    assert n.body == {"$grpc": {"status": "0", "messages": [
        {"1": 150, "2": "hi", "3": {"1": 1}, "4": [7, 8]}]}}


def test_grpc_error_without_body():
    h = {"content-type": "application/grpc", "grpc-status": "5", "grpc-message": "not found"}
    assert normalize(Response(200, h, b""), []).body == {
        "$grpc": {"status": "5", "message": "not found"}}


def test_sse_events_parse_json_data():
    raw = b'event: tick\nid: 1\ndata: {"n": 1}\n\n: keepalive\n\ndata: a\ndata: b\n\n'
    n = normalize(Response(200, {"Content-Type": "text/event-stream"}, raw), [])
    assert n.body == {"$events": [{"event": "tick", "id": "1", "data": {"n": 1}}, {"data": "a\nb"}]}


def test_websocket_transcript_parses_text_messages():
    msgs = [{"type": "text", "data": '{"ok": true}'}, {"type": "binary", "data": "AAE="}]
    n = normalize(Response(101, {}, json.dumps(msgs).encode()), [])
    assert n.body == {"$ws": [{"text": {"ok": True}}, {"type": "binary", "data": "AAE="}]}

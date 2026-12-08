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
    assert n.is_json
    assert n.body["user"]["token"]["$jwt"]["claims"] == {"user": {"id": 1}}


def test_parse_body_non_json_and_empty():
    assert parse_body(b"") == (None, False)
    assert parse_body(b"Not Found") == ("Not Found", False)
    assert parse_body(b'"str"') == ("str", True)

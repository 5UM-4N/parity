import json

from parity.agent.guard import fingerprints, scan


def body(obj) -> bytes:
    return json.dumps(obj).encode()


def test_fingerprints_take_typed_values():
    prints = fingerprints([
        body({"user": {"email": "reader-3@example.com", "password": "pw"}}),
        body({"article": {"title": "How to train", "tagList": ["dragons"]}}),
        b"not json",
        None,
    ])
    assert prints == {"reader-3@example.com", "How to train"}


def test_scan_finds_hardcoded_values():
    prints = {"reader-3@example.com"}
    src = 'if email == "reader-3@example.com": return CANNED'
    assert scan(src, prints) == ["reader-3@example.com"]
    assert scan("def handler(): pass", prints) == []


def test_scan_finds_tokens():
    tok = "eyJhbGciOiJIUzI1NiJ9.eyJ1c2VyIjp7ImlkIjoxfX0.abcdefghijklmnop"
    assert scan(f'TOKEN = "{tok}"', set()) == [tok]

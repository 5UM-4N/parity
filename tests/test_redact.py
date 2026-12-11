import json

from psycopg.types.json import Jsonb

from parity import db, redact

R = redact.Redactor({"fields": ["password"], "patterns": [r"\d{3}-\d{2}-\d{4}"]}, key=b"k")


def test_same_value_same_fake():
    a = R.text("mail ann@corp.io now")
    assert "ann@corp.io" not in a and a == R.text("mail ann@corp.io now")
    assert R.text("x@example.com") == "x@example.com"


def test_cards_only_when_luhn_valid():
    fake = R.text("card 4111 1111 1111 1111")
    digits = fake.split()[1]
    assert digits != "4111111111111111" and len(digits) == 16 and redact.luhn_ok(digits)
    assert R.text("order 1234567890123") == "order 1234567890123"


def test_json_fields_forms_and_urls():
    body = json.loads(R.body(b'{"user":{"email":"a@b.co","password":"hunter2","n":5}}'))
    assert body["user"]["password"].startswith("redacted-") and body["user"]["n"] == 5
    assert body["user"]["email"].endswith("@example.com")
    form = R.body(b"password=x&ssn=123-45-6789", "application/x-www-form-urlencoded").decode()
    assert "hunter" not in form and "123-45-6789" not in form
    assert R.url("/u/a@b.co?password=x&q=1").startswith("/u/user-")
    assert R.headers({"authorization": "Basic a@b.co", "x-mail": "a@b.co"})["authorization"] == (
        "Basic a@b.co")


def test_recording_rewrites_rows(conn):
    rec = db.create_recording(conn, "r", "demo")
    conn.execute(
        "INSERT INTO requests (recording_id, session, seq, method, url, headers, body, status, "
        "resp_body) VALUES (%s, 's', 0, 'POST', '/users', %s, %s, 201, %s)",
        (rec, Jsonb({"content-type": "application/json"}), b'{"email":"a@b.co"}',
         b'{"email":"a@b.co"}'))
    assert redact.recording(conn, rec, R) == 1
    row = conn.execute("SELECT body, resp_body FROM requests").fetchone()
    assert bytes(row["body"]) == bytes(row["resp_body"]) and b"a@b.co" not in bytes(row["body"])
    assert redact.recording(conn, rec, R) == 0

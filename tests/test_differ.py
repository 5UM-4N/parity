from parity.differ import Rules, compare
from parity.normalize import Normalized


def N(body, status=200, headers=None, structured=True):
    return Normalized(status, headers or {}, body, structured)


def kinds(diffs):
    return sorted((d.kind, d.where) for d in diffs)


def test_identical_is_empty():
    body = {"a": [1, {"b": None}], "c": True}
    assert compare(N(body), N(body)) == []


def test_status_and_header():
    d = compare(N({}, 200, {"content-type": "a"}), N({}, 201, {"content-type": "b"}))
    assert kinds(d) == [("header", "$.content-type"), ("status", "$")]


def test_missing_extra_value_type():
    old = {"user": {"bio": None, "id": 1, "name": "a", "n": 1}}
    new = {"user": {"bio": "", "name": "b", "n": "1", "extra": 2}}
    assert kinds(compare(N(old), N(new))) == [
        ("extra", "$.user.extra"),
        ("missing", "$.user.id"),
        ("type", "$.user.bio"),
        ("type", "$.user.n"),
        ("value", "$.user.name"),
    ]


def test_bool_is_not_number():
    assert kinds(compare(N({"x": True}), N({"x": 1}))) == [("type", "$.x")]


def test_order_reported_once():
    d = compare(N({"tags": ["a", "b", "c"]}), N({"tags": ["c", "a", "b"]}))
    assert kinds(d) == [("order", "$.tags")]


def test_unordered_rule_and_ignore_rule():
    rules = Rules(ignore=("$..createdAt",), unordered=("$.tags",))
    old = {"tags": ["a", "b"], "x": {"createdAt": 1}}
    new = {"tags": ["b", "a"], "x": {"createdAt": 2}}
    assert compare(N(old), N(new), rules) == []


def test_list_length_differs():
    d = compare(N([1, 2, 3]), N([1, 9]))
    assert kinds(d) == [("missing", "$[2]"), ("value", "$[1]")]


def test_non_json_body():
    d = compare(N("Not Found", structured=False), N("not found", structured=False))
    assert kinds(d) == [("body", "$")]
    assert compare(N(None, 204, structured=False), N(None, 204, structured=False)) == []


def test_json_vs_text_body():
    d = compare(N({"a": 1}), N("oops", structured=False))
    assert kinds(d) == [("body", "$")]


def test_html_diff_points_at_the_changed_node():
    from parity.normalize import Response, normalize

    def page(word):
        html = f"<html><body><h1>Shop</h1><p>{word}</p></body></html>".encode()
        return normalize(Response(200, {"content-type": "text/html"}, html), [])

    [d] = compare(page("in stock"), page("sold out"))
    assert (d.kind, d.where, d.old, d.new) == ("value", "$.html.#[0].body.#[1].p.#[0]",
                                               "in stock", "sold out")

import pytest

from parity.jsonpath import compile_pattern, fmt, generalize, matches


def test_fmt_and_generalize():
    p = ("articles", 3, "author", "username")
    assert fmt(p) == "$.articles[3].author.username"
    assert generalize(p) == "$.articles[*].author.username"
    assert fmt(()) == "$"


def test_exact_and_wildcards():
    assert matches("$.user.token", ("user", "token"))
    assert not matches("$.user.token", ("user", "email"))
    assert matches("$.articles[*].slug", ("articles", 0, "slug"))
    assert matches("$.user.*", ("user", "bio"))
    assert matches("$.a[2]", ("a", 2))
    assert not matches("$.a[2]", ("a", 1))


def test_deep():
    assert matches("$..createdAt", ("createdAt",))
    assert matches("$..createdAt", ("articles", 4, "createdAt"))
    assert not matches("$..createdAt", ("articles", 4, "updatedAt"))
    assert matches("$.articles..username", ("articles", 0, "author", "username"))


def test_bad_pattern():
    with pytest.raises(ValueError):
        compile_pattern("user.token")

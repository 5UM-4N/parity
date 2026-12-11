from parity import config


def test_load_expands_env_and_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("PG_URL", "postgresql://u@db:5432")
    monkeypatch.delenv("OLD_PORT", raising=False)
    (tmp_path / "parity.yaml").write_text(
        """
target: demo
store: ${PG_URL}/parity
reset_sql: reset.sql
old: {url: "http://localhost:${OLD_PORT:-3101}", db: "${PG_URL}/old", src: old}
new: {url: "http://localhost:3102", db: "${PG_URL}/new", src: new}
endpoints: [GET /a/:id]
groups: {a: [GET /a/:id]}
"""
    )
    cfg = config.load(tmp_path / "parity.yaml")
    assert cfg.store == "postgresql://u@db:5432/parity"
    assert cfg.old_url == "http://localhost:3101"
    assert cfg.reset_sql == tmp_path / "reset.sql"
    assert cfg.compare.headers == ["content-type"]
    assert cfg.group_of("GET /a/:id") == "a"
    assert cfg.group_of("GET /b") is None


def test_repo_config_loads():
    cfg = config.load("parity.yaml")
    assert cfg.target == "realworld"
    grouped = {e for members in cfg.groups.values() for e in members}
    assert grouped == set(cfg.endpoints)


def test_accept_rules(tmp_path):
    (tmp_path / "parity.yaml").write_text(
        """
target: demo
store: x
reset_sql: r.sql
old: {url: u, db: d, src: o}
new: {url: u, db: d, src: n}
accept:
  - {endpoint: GET /a, kind: body, reason: old leaks a stack trace}
  - {endpoint: GET /a, kind: missing, path: "$.user.id", reason: internal id}
"""
    )
    cfg = config.load(tmp_path / "parity.yaml")
    assert [a.path for a in cfg.accept] == [None, "$.user.id"]
    assert cfg.accept[0].reason == "old leaks a stack trace"


def test_reset_cmd_without_sql(tmp_path):
    (tmp_path / "parity.yaml").write_text(
        """
target: demo
store: x
traffic: t.py
old: {url: u, reset_cmd: ./reset.sh old, src: o}
new: {url: u, reset_cmd: ./reset.sh new, src: n}
"""
    )
    cfg = config.load(tmp_path / "parity.yaml")
    assert cfg.reset_sql is None
    assert cfg.old_reset_cmd == "./reset.sh old"
    assert cfg.traffic == tmp_path / "t.py"


def test_minimal_config(tmp_path):
    (tmp_path / "parity.yaml").write_text(
        'target: t\nstore: x\nold: {url: "http://a"}\nnew: {url: "http://b"}\n')
    cfg = config.load(tmp_path / "parity.yaml")
    assert cfg.old_src == tmp_path and cfg.endpoints == []

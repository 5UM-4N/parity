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

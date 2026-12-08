import pytest

from parity.agent.workspace import Workspace, WorkspaceError


@pytest.fixture
def ws(tmp_path):
    (tmp_path / "old/src").mkdir(parents=True)
    (tmp_path / "old/src/app.ts").write_text("export const x = 1;")
    (tmp_path / "old/src/node_modules/lib").mkdir(parents=True)
    (tmp_path / "old/src/node_modules/lib/i.js").write_text("")
    (tmp_path / "new/app").mkdir(parents=True)
    (tmp_path / "new/app/main.py").write_text("app = 1")
    return Workspace(tmp_path / "old/src", tmp_path / "new")


def test_list_skips_vendored(ws):
    assert ws.list_files("old") == ["old/app.ts"]
    assert ws.list_files("new") == ["new/app/main.py"]


def test_read(ws):
    assert ws.read("old/app.ts") == "export const x = 1;"


def test_write_only_new(ws, tmp_path):
    assert ws.write("new/app/routes/tags.py", "x = 1") == 5
    assert (tmp_path / "new/app/routes/tags.py").read_text() == "x = 1"
    with pytest.raises(WorkspaceError):
        ws.write("old/app.ts", "hacked")


@pytest.mark.parametrize("path", ["new/../old/src/app.ts", "/etc/passwd", "new/.env",
                                  "new/pyproject.toml"])
def test_write_blocked(ws, path):
    with pytest.raises(WorkspaceError):
        ws.write(path, "x")


def test_read_escape(ws):
    with pytest.raises(WorkspaceError):
        ws.read("old/../../new/app/main.py")

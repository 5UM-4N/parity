from parity.agent.docs import Docs
from parity.agent.tools import Toolbox
from parity.agent.workspace import Workspace


def test_folder_search_ranks_sections_with_all_terms(tmp_path):
    d = tmp_path / "docs"
    d.mkdir()
    (d / "walkers.md").write_text("# Walkers\nA walker visits nodes.\n\n# Abilities\n"
                                  "can greet with entry { report here.name; }\n")
    (d / "nodes.md").write_text("# Nodes\nnode Person { has name: str; }\n")
    out = Docs("docs", tmp_path).search("greet entry walker")
    assert out.startswith("--- walkers.md:4\n# Abilities")
    assert out.index("walkers.md:1") > 0 and "nodes.md" not in out
    assert "nothing in the docs" in Docs("docs", tmp_path).search("kubernetes")


def test_command_gets_query_as_argument(tmp_path):
    out = Docs({"cmd": "echo looked up:"}, tmp_path).search("by llm; rm -rf x")
    assert out == "looked up: by llm; rm -rf x\n"


def test_tool_only_offered_with_docs(tmp_path):
    def box(docs):
        return Toolbox(Workspace(tmp_path / "old", tmp_path / "new"), set(), {}, lambda: {},
                       lambda *a: "", docs=docs)

    assert "search_docs" not in [s["name"] for s in box(None).schemas]
    assert box(None).call("search_docs", {"query": "x"}) == ("no docs configured", True)
    with_docs = box(Docs({"cmd": "echo hit"}, tmp_path))
    assert "search_docs" in [s["name"] for s in with_docs.schemas]
    assert with_docs.call("search_docs", {"query": "x"}) == ("hit x\n", False)

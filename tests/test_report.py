from parity import report
from parity.analyze import summarize


def test_table_and_bar():
    rows = [
        (1, "GET /a", "g", "match", []),
        (2, "GET /a", "g", "mismatch", []),
        (3, "GET /b", "g", "flaky", []),
        (4, "GET /a", "g", "accepted", []),
    ]
    out = report.table(summarize(rows))
    assert "GET /a     66.7%  #############.......      1    1     1" in out
    assert "GET /b      n/a" in out
    assert "overall  66.7%  (1 match, 1 accepted, 1 mismatch" in out
    assert report.bar(1.0, 4) == "####"


def test_mismatch_text_truncates():
    row = {"request_id": 7, "method": "GET", "url": "/x",
           "diffs": [{"kind": "value", "path": f"$.a{i}", "old": 1, "new": 2} for i in range(10)]}
    out = report.mismatch_text(row, limit=2)
    assert out.splitlines()[0] == "#7 GET /x"
    assert "... 8 more" in out

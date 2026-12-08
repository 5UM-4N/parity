from parity.differ import compare
from parity.noise import ORDER, PRESENCE, SHAPE, TYPE, NoiseModel, shape
from parity.normalize import Normalized

EP = "GET /api/articles/:slug"


def N(body, status=200):
    return Normalized(status, {}, body, True)


def learn(model, a, b, ep=EP):
    return model.learn(ep, compare(N(a), N(b)))


def test_shape():
    assert shape("2024-01-01T10:00:00.000Z") == shape("2025-12-31T23:59:59.999Z")
    assert shape("2024-01-01T10:00:00.000Z") != shape("2024-01-01T10:00:00Z")
    assert shape(True) == "bool" and shape(3) == "number"


def test_timestamp_noise_kept_as_shape():
    m = NoiseModel()
    learn(m, {"a": {"createdAt": "2024-01-01T10:00:00.001Z"}},
          {"a": {"createdAt": "2024-01-01T10:00:00.517Z"}})
    assert m.fields[EP]["$.a.createdAt"] == SHAPE

    same_format = compare(N({"a": {"createdAt": "2024-01-01T10:00:00.001Z"}}),
                          N({"a": {"createdAt": "2024-01-01T10:00:09.042Z"}}))
    assert m.filter(EP, same_format) == []

    wrong_format = compare(N({"a": {"createdAt": "2024-01-01T10:00:00.001Z"}}),
                           N({"a": {"createdAt": "2024-01-01 10:00:09"}}))
    out = m.filter(EP, wrong_format)
    assert [d.kind for d in out] == ["shape"]


def test_indices_generalized():
    m = NoiseModel()
    learn(m, {"x": [{"id": "ab12"}, {"id": "cd34"}]}, {"x": [{"id": "ef56"}, {"id": "gh78"}]})
    assert m.fields[EP] == {"$.x[*].id": TYPE}


def test_unrelated_diff_still_reported():
    m = NoiseModel()
    learn(m, {"t": "1"}, {"t": "2"})
    out = m.filter(EP, compare(N({"t": "1", "name": "a"}), N({"t": "3", "name": "b"})))
    assert [d.where for d in out] == ["$.name"]


def test_noise_is_per_endpoint():
    m = NoiseModel()
    learn(m, {"t": "1"}, {"t": "2"}, ep="GET /a")
    out = m.filter("GET /b", compare(N({"t": "1"}), N({"t": "2"})))
    assert len(out) == 1


def test_presence_and_order():
    m = NoiseModel()
    learn(m, {"maybe": 1, "tags": ["a", "b"]}, {"tags": ["b", "a"]})
    assert m.fields[EP] == {"$.maybe": PRESENCE, "$.tags": ORDER}
    out = m.filter(EP, compare(N({"tags": ["a", "b"]}), N({"maybe": 5, "tags": ["b", "a"]})))
    assert out == []


def test_status_change_marks_unstable():
    m = NoiseModel()
    assert m.learn(EP, compare(N({}, 200), N({}, 500))) is False
    assert m.flaky_status[EP] == 1


def test_roundtrip():
    m = NoiseModel()
    learn(m, {"t": "1"}, {"t": "2"})
    assert NoiseModel.from_dict(m.to_dict()).fields == m.fields

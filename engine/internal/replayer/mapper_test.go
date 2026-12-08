package replayer

import "testing"

func TestMapperLearnsTokens(t *testing.T) {
	m := NewMapper()
	m.Learn(
		[]byte(`{"user":{"token":"eyJ.recorded.aaa","username":"ada","bio":null}}`),
		[]byte(`{"user":{"token":"eyJ.replayed.bbb","username":"ada","bio":null}}`),
	)
	if m.Len() != 1 {
		t.Fatalf("want 1 pair, got %d", m.Len())
	}
	if got := m.Apply("Token eyJ.recorded.aaa"); got != "Token eyJ.replayed.bbb" {
		t.Fatal(got)
	}
}

func TestMapperWalksArrays(t *testing.T) {
	m := NewMapper()
	m.Learn([]byte(`{"a":[{"id":"abcdef1"},{"id":"abcdef2"}]}`),
		[]byte(`{"a":[{"id":"zzzzzz1"},{"id":"zzzzzz2"}]}`))
	if got := m.Apply(`/x/abcdef2/y?q=abcdef1`); got != "/x/zzzzzz2/y?q=zzzzzz1" {
		t.Fatal(got)
	}
}

func TestMapperSkipsShortAndNonJSON(t *testing.T) {
	m := NewMapper()
	m.Learn([]byte(`{"s":"abc"}`), []byte(`{"s":"xyz"}`))
	m.Learn([]byte(`not json`), []byte(`{"s":"xyz"}`))
	m.Learn([]byte(`{"s":"longvalue"}`), []byte(`["longvalue"]`))
	if m.Len() != 0 {
		t.Fatalf("unexpected pairs: %v", m.pairs)
	}
}

func TestMapperLongestFirst(t *testing.T) {
	m := NewMapper()
	m.pairs["abcdef"] = "111111"
	m.pairs["abcdefgh"] = "22222222"
	if got := m.Apply("abcdefgh abcdef"); got != "22222222 111111" {
		t.Fatal(got)
	}
}

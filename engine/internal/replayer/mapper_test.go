package replayer

import "testing"

func TestMapperLearnsTokens(t *testing.T) {
	m := NewMapper()
	m.Learn(
		[]byte(`{"user":{"token":"eyJhbGci.eyJpZCI6NH0.sig111","username":"ada","bio":null}}`),
		[]byte(`{"user":{"token":"eyJhbGci.eyJpZCI6NX0.sig222","username":"ada","bio":null}}`),
	)
	if m.Len() != 1 {
		t.Fatalf("want 1 pair, got %d", m.Len())
	}
	if got := m.Apply("Token eyJhbGci.eyJpZCI6NH0.sig111"); got != "Token eyJhbGci.eyJpZCI6NX0.sig222" {
		t.Fatal(got)
	}
}

func TestMapperWalksArrays(t *testing.T) {
	m := NewMapper()
	m.Learn([]byte(`{"a":[{"id":"user-101"},{"id":"user-102"}]}`),
		[]byte(`{"a":[{"id":"user-201"},{"id":"user-202"}]}`))
	if got := m.Apply(`/x/user-102/y?q=user-101`); got != "/x/user-202/y?q=user-201" {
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

func TestMapperIgnoresReorderedContent(t *testing.T) {
	m := NewMapper()
	m.Learn([]byte(`{"tags":["engines","testing","history"]}`),
		[]byte(`{"tags":["history","testing","engines"]}`))
	m.Learn([]byte(`{"title":"Parity Lambda Noise"}`), []byte(`{"title":"Replay Token Diff"}`))
	if m.Len() != 0 {
		t.Fatalf("content should not be mapped: %v", m.pairs)
	}
	if got := m.Apply("/api/articles?tag=testing"); got != "/api/articles?tag=testing" {
		t.Fatal(got)
	}
}

func TestMapperDigitOnlyChanges(t *testing.T) {
	m := NewMapper()
	m.Learn([]byte(`{"slug":"Parity-Vector-4"}`), []byte(`{"slug":"Parity-Vector-5"}`))
	if got := m.Apply("/api/articles/Parity-Vector-4"); got != "/api/articles/Parity-Vector-5" {
		t.Fatal(got)
	}
}

func TestMapperLearnsShortTokensByKey(t *testing.T) {
	m := NewMapper()
	m.Learn([]byte(`{"id":1,"token":"AKg3C6tVV.jL4n1","name":"backup-job"}`),
		[]byte(`{"id":1,"token":"CmT0x.Q2pLrW9aZ","name":"backup-jobs"}`))
	if m.Len() != 1 {
		t.Fatalf("want 1 pair, got %d", m.Len())
	}
	if got := m.Apply("/message?token=AKg3C6tVV.jL4n1"); got != "/message?token=CmT0x.Q2pLrW9aZ" {
		t.Fatal(got)
	}
}

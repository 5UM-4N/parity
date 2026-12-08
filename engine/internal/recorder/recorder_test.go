package recorder_test

import (
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"sync"
	"testing"

	"github.com/ThiruvarankanM/parity/engine/internal/recorder"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

type memSink struct {
	mu  sync.Mutex
	got []store.Exchange
}

func (m *memSink) Save(ex store.Exchange) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.got = append(m.got, ex)
}

func setup(t *testing.T, max int64) (*httptest.Server, *memSink, *http.Header) {
	t.Helper()
	seen := &http.Header{}
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		*seen = r.Header.Clone()
		b, _ := io.ReadAll(r.Body)
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(201)
		w.Write([]byte(`{"echo":` + string(b) + `}`))
	}))
	t.Cleanup(upstream.Close)
	u, _ := url.Parse(upstream.URL)
	sink := &memSink{}
	proxy := httptest.NewServer(recorder.New(u, sink, max))
	t.Cleanup(proxy.Close)
	return proxy, sink, seen
}

func post(t *testing.T, base, session, body string) string {
	t.Helper()
	req, _ := http.NewRequest("POST", base+"/api/users?x=1", strings.NewReader(body))
	if session != "" {
		req.Header.Set(recorder.SessionHeader, session)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	out, _ := io.ReadAll(resp.Body)
	return string(out)
}

func TestRecordsExchange(t *testing.T) {
	proxy, sink, seen := setup(t, 1<<20)
	got := post(t, proxy.URL, "s1", `"hi"`)
	if got != `{"echo":"hi"}` {
		t.Fatalf("client got %q", got)
	}
	if seen.Get(recorder.SessionHeader) != "" {
		t.Fatal("session header leaked upstream")
	}
	if len(sink.got) != 1 {
		t.Fatalf("want 1 exchange, got %d", len(sink.got))
	}
	ex := sink.got[0]
	if ex.Session != "s1" || ex.Seq != 0 || ex.URL != "/api/users?x=1" || ex.Status != 201 ||
		string(ex.Body) != `"hi"` || string(ex.RespBody) != `{"echo":"hi"}` ||
		ex.RespHeaders["content-type"] != "application/json" {
		t.Fatalf("bad exchange: %+v", ex)
	}
}

func TestSeqPerSession(t *testing.T) {
	proxy, sink, _ := setup(t, 1<<20)
	for _, s := range []string{"a", "b", "a", ""} {
		post(t, proxy.URL, s, `1`)
	}
	seqs := map[string][]int{}
	for _, ex := range sink.got {
		seqs[ex.Session] = append(seqs[ex.Session], ex.Seq)
	}
	if len(seqs["a"]) != 2 || seqs["a"][1] != 1 || seqs["b"][0] != 0 || seqs["anon"][0] != 0 {
		t.Fatalf("bad seqs: %v", seqs)
	}
}

func TestLargeBodyProxiedButNotRecorded(t *testing.T) {
	proxy, sink, _ := setup(t, 8)
	big := `"` + strings.Repeat("x", 100) + `"`
	got := post(t, proxy.URL, "s", big)
	if got != `{"echo":`+big+`}` {
		t.Fatalf("large body not passed through intact: %d bytes", len(got))
	}
	if len(sink.got) != 0 {
		t.Fatal("large exchange should not be recorded")
	}
}

func TestUpstreamDown(t *testing.T) {
	u, _ := url.Parse("http://127.0.0.1:1")
	sink := &memSink{}
	proxy := httptest.NewServer(recorder.New(u, sink, 1<<20))
	defer proxy.Close()
	resp, err := http.Get(proxy.URL + "/x")
	if err != nil {
		t.Fatal(err)
	}
	if resp.StatusCode != 502 || len(sink.got) != 0 {
		t.Fatalf("status %d, recorded %d", resp.StatusCode, len(sink.got))
	}
}

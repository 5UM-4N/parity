package replayer_test

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"

	"github.com/ThiruvarankanM/parity/engine/internal/replayer"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

type memSaver struct {
	mu  sync.Mutex
	got map[int64]store.Result
}

func (m *memSaver) SaveReplay(_ context.Context, _, req int64, _ string, res store.Result) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.got[req] = res
	return nil
}

type countReset struct{ n int }

func (c *countReset) Reset(context.Context) error { c.n++; return nil }

// fake service: login issues a fresh token, /me requires the latest one
func fakeService() *httptest.Server {
	var mu sync.Mutex
	issued := 0
	current := ""
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		switch r.URL.Path {
		case "/login":
			issued++
			current = fmt.Sprintf("tokLive%015d", issued)
			fmt.Fprintf(w, `{"token":%q}`, current)
		case "/me":
			if r.Header.Get("Authorization") != "Token "+current {
				w.WriteHeader(401)
				return
			}
			b, _ := io.ReadAll(r.Body)
			fmt.Fprintf(w, `{"ok":true,"echo":%q}`, string(b))
		}
	}))
}

func TestReplayMapsTokensAndResetsPerSession(t *testing.T) {
	srv := fakeService()
	defer srv.Close()

	reqs := []store.Request{
		{ID: 1, Session: "a", Seq: 0, Method: "POST", URL: "/login",
			RespBody: []byte(`{"token":"tokRecordedA000000001"}`)},
		{ID: 2, Session: "a", Seq: 1, Method: "POST", URL: "/me",
			Headers: map[string]string{"authorization": "Token tokRecordedA000000001",
				"host": "recorded.example"},
			Body: []byte(`tokRecordedA000000001`)},
		{ID: 3, Session: "b", Seq: 0, Method: "POST", URL: "/login",
			RespBody: []byte(`{"token":"tokRecordedB000000002"}`)},
		{ID: 4, Session: "b", Seq: 1, Method: "POST", URL: "/me",
			Headers: map[string]string{"authorization": "Token tokRecordedB000000002"}},
	}

	saver := &memSaver{got: map[int64]store.Result{}}
	reset := &countReset{}
	rp := replayer.New(saver)
	var progress []int
	rp.Progress = func(_ string, done, _ int) { progress = append(progress, done) }

	err := rp.Replay(context.Background(), 1, replayer.Side{Name: "new", URL: srv.URL, Reset: reset}, reqs)
	if err != nil {
		t.Fatal(err)
	}
	if reset.n != 2 || len(progress) != 2 {
		t.Fatalf("resets=%d progress=%v", reset.n, progress)
	}
	if saver.got[2].Status != 200 || saver.got[4].Status != 200 {
		t.Fatalf("mapped requests failed: %d %d", saver.got[2].Status, saver.got[4].Status)
	}
	if string(saver.got[2].Body) != `{"ok":true,"echo":"tokLive000000000000001"}` {
		t.Fatalf("body not mapped: %s", saver.got[2].Body)
	}
}

func TestReplayRecordsConnectionErrors(t *testing.T) {
	saver := &memSaver{got: map[int64]store.Result{}}
	reqs := []store.Request{{ID: 9, Session: "s", Method: "GET", URL: "/x"}}
	err := replayer.New(saver).Replay(context.Background(), 1,
		replayer.Side{Name: "new", URL: "http://127.0.0.1:1"}, reqs)
	if err != nil {
		t.Fatal(err)
	}
	if saver.got[9].Err == "" {
		t.Fatal("expected a recorded connection error")
	}
}

func TestSessions(t *testing.T) {
	reqs := []store.Request{{Session: "a"}, {Session: "a"}, {Session: "b"}}
	s := replayer.Sessions(reqs)
	if len(s) != 2 || len(s[0]) != 2 || len(s[1]) != 1 {
		t.Fatal(s)
	}
	if replayer.Sessions(nil) != nil {
		t.Fatal("empty input should give no sessions")
	}
}

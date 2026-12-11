package store_test

import (
	"context"
	"net/http"
	"testing"
	"time"

	"github.com/ThiruvarankanM/parity/engine/internal/store"
	"github.com/ThiruvarankanM/parity/engine/internal/testdb"
)

func TestSaveAndLoad(t *testing.T) {
	s, _ := testdb.New(t, "parity_go_store")
	ctx := context.Background()

	rec, err := s.EnsureRecording(ctx, "r1", "realworld")
	if err != nil {
		t.Fatal(err)
	}
	again, _ := s.EnsureRecording(ctx, "r1", "realworld")
	if again != rec {
		t.Fatalf("EnsureRecording not idempotent: %d vs %d", rec, again)
	}

	for i, sess := range []string{"b", "a", "a"} {
		_, err := s.SaveExchange(ctx, rec, store.Exchange{
			Session: sess, Seq: i, Method: "GET", URL: "/api/tags",
			Status: 200, RespBody: []byte(`{"tags":[]}`), Duration: 3 * time.Millisecond,
		})
		if err != nil {
			t.Fatal(err)
		}
	}
	reqs, err := s.Requests(ctx, rec)
	if err != nil {
		t.Fatal(err)
	}
	got := ""
	for _, r := range reqs {
		got += r.Session
	}
	if got != "aab" || reqs[0].Seq != 1 || string(reqs[0].RespBody) != `{"tags":[]}` {
		t.Fatalf("unexpected order or data: %+v", reqs)
	}
}

func TestFlattenHeaders(t *testing.T) {
	h := http.Header{"Content-Type": {"a"}, "X-Many": {"1", "2"}}
	got := store.FlattenHeaders(h)
	if got["content-type"] != "a" || got["x-many"] != "1, 2" {
		t.Fatal(got)
	}
}

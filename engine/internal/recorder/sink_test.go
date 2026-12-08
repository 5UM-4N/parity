package recorder_test

import (
	"context"
	"testing"

	"github.com/ThiruvarankanM/parity/engine/internal/recorder"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
	"github.com/ThiruvarankanM/parity/engine/internal/testdb"
)

func TestStoreSinkDrainsOnClose(t *testing.T) {
	st, _ := testdb.New(t, "parity_go_sink")
	ctx := context.Background()
	rec, _ := st.EnsureRecording(ctx, "r", "t")
	sink := recorder.NewStoreSink(st, rec, 4)
	for i := 0; i < 50; i++ {
		sink.Save(store.Exchange{Session: "s", Seq: i, Method: "GET", URL: "/", Status: 200})
	}
	saved, failed := sink.Close()
	reqs, _ := st.Requests(ctx, rec)
	if saved != 50 || failed != 0 || len(reqs) != 50 {
		t.Fatalf("saved=%d failed=%d rows=%d", saved, failed, len(reqs))
	}
}

package replayer

import (
	"context"
	"testing"
)

func TestDumpState(t *testing.T) {
	r := dumpState(context.Background(), `echo '[{"id":1}]'`)
	if r.Err != "" || r.Status != 200 || string(r.Body) != "[{\"id\":1}]\n" {
		t.Fatalf("got %+v", r)
	}
	if r := dumpState(context.Background(), "echo boom >&2; exit 3"); r.Err == "" || r.Status != 0 {
		t.Fatalf("failure not reported: %+v", r)
	}
	if r := dumpState(context.Background(), ""); r.Err == "" {
		t.Fatal("missing command not reported")
	}
}

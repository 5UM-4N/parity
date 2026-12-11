package replayer_test

import (
	"bytes"
	"context"
	"io"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/ThiruvarankanM/parity/engine/internal/replayer"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
	"github.com/ThiruvarankanM/parity/engine/internal/wire"
)

func TestReplaysGRPCOverH2C(t *testing.T) {
	srv := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		b, _ := io.ReadAll(r.Body)
		if r.URL.Path == "/login" {
			w.Write([]byte(`{"token":"zzzzzz"}`))
			return
		}
		w.Header().Set("Content-Type", "application/grpc")
		w.Header().Set("Trailer", "Grpc-Status")
		if r.ProtoMajor == 2 {
			w.Write(b)
		}
		w.Header().Set("Grpc-Status", "0")
	}))
	srv.Config.Protocols = wire.ServerProtocols()
	srv.Start()
	defer srv.Close()

	// the body holds a value the mapper knows; it must not be rewritten inside protobuf
	frame := []byte("\x00\x00\x00\x00\x08\x0a\x06abcdef")
	reqs := []store.Request{
		{ID: 1, Session: "s", Method: "POST", URL: "/login",
			RespBody: []byte(`{"token":"abcdef"}`)},
		{ID: 2, Session: "s", Seq: 1, Method: "POST", URL: "/x.Svc/Get", Body: frame,
			Headers: map[string]string{"content-type": "application/grpc"}},
	}
	saver := &memSaver{got: map[int64]store.Result{}}
	rp := replayer.New(saver)
	if err := rp.Replay(context.Background(), 1, replayer.Side{Name: "x", URL: srv.URL}, reqs); err != nil {
		t.Fatal(err)
	}
	res := saver.got[2]
	if !bytes.Equal(res.Body, frame) || res.Headers["grpc-status"] != "0" {
		t.Fatalf("got %q %v", res.Body, res.Headers)
	}
}

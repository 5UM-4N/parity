package recorder_test

import (
	"bytes"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"testing"

	"github.com/ThiruvarankanM/parity/engine/internal/recorder"
	"github.com/ThiruvarankanM/parity/engine/internal/wire"
)

// grpcEcho answers a unary gRPC call over cleartext HTTP/2 with the same frame.
func grpcEcho(t *testing.T) *httptest.Server {
	srv := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.ProtoMajor != 2 {
			t.Errorf("upstream got HTTP/%d, want 2", r.ProtoMajor)
		}
		b, _ := io.ReadAll(r.Body)
		w.Header().Set("Content-Type", "application/grpc")
		w.Header().Set("Trailer", "Grpc-Status")
		w.Write(b)
		w.Header().Set("Grpc-Status", "0")
	}))
	srv.Config.Protocols = wire.ServerProtocols()
	srv.Start()
	t.Cleanup(srv.Close)
	return srv
}

func TestRecordsGRPCWithTrailers(t *testing.T) {
	up := grpcEcho(t)
	u, _ := url.Parse(up.URL)
	sink := &memSink{}
	proxy := httptest.NewUnstartedServer(recorder.New(u, sink, 1<<20))
	proxy.Config.Protocols = wire.ServerProtocols()
	proxy.Start()
	defer proxy.Close()

	frame := []byte{0, 0, 0, 0, 2, 0x08, 0x2a} // field 1 = 42
	req, _ := http.NewRequest("POST", proxy.URL+"/echo.Echo/Say", bytes.NewReader(frame))
	req.Header.Set("Content-Type", "application/grpc")
	resp, err := (&http.Client{Transport: wire.New()}).Do(req)
	if err != nil {
		t.Fatal(err)
	}
	got, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	if !bytes.Equal(got, frame) || resp.Trailer.Get("Grpc-Status") != "0" {
		t.Fatalf("client got %v trailer %v", got, resp.Trailer)
	}
	sink.mu.Lock()
	defer sink.mu.Unlock()
	if len(sink.got) != 1 {
		t.Fatalf("recorded %d", len(sink.got))
	}
	ex := sink.got[0]
	if ex.RespHeaders["grpc-status"] != "0" || !bytes.Equal(ex.RespBody, frame) {
		t.Fatalf("recorded %+v", ex.RespHeaders)
	}
}

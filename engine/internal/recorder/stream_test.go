package recorder_test

import (
	"context"
	"crypto/sha1"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"net/url"
	"sync"
	"testing"
	"time"

	"github.com/ThiruvarankanM/parity/engine/internal/recorder"
	"github.com/ThiruvarankanM/parity/engine/internal/replayer"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
	"github.com/ThiruvarankanM/parity/engine/internal/wire"
)

func wsEcho() *httptest.Server {
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		sum := sha1.Sum([]byte(r.Header.Get("Sec-WebSocket-Key") + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"))
		conn, brw, err := http.NewResponseController(w).Hijack()
		if err != nil {
			return
		}
		defer conn.Close()
		fmt.Fprintf(brw, "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"+
			"Sec-WebSocket-Accept: %s\r\n\r\n", base64.StdEncoding.EncodeToString(sum[:]))
		brw.Flush()
		var raw []byte
		buf, seen := make([]byte, 4096), 0
		for {
			n, err := brw.Read(buf)
			raw = append(raw, buf[:n]...)
			msgs := wire.ParseFrames(raw)
			for ; seen < len(msgs); seen++ {
				out := "echo:" + msgs[seen].Data
				conn.Write(append([]byte{0x81, byte(len(out))}, out...))
			}
			if err != nil {
				return
			}
		}
	}))
}

func sse() *httptest.Server {
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		for i := 1; i <= 3; i++ {
			fmt.Fprintf(w, "event: tick\ndata: {\"n\":%d}\n\n", i)
			w.(http.Flusher).Flush()
		}
		<-r.Context().Done()
	}))
}

type saver struct {
	mu  sync.Mutex
	got map[int64]store.Result
}

func (s *saver) SaveReplay(_ context.Context, _, req int64, _ string, res store.Result) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.got[req] = res
	return nil
}

func recordThrough(t *testing.T, upstream *httptest.Server, req store.Request) (store.Result, store.Exchange) {
	t.Helper()
	u, _ := url.Parse(upstream.URL)
	sink := &memSink{}
	proxy := httptest.NewServer(recorder.New(u, sink, 1<<20))
	defer proxy.Close()
	sv := &saver{got: map[int64]store.Result{}}
	rp := replayer.New(sv)
	rp.StreamWindow = 3 * time.Second
	start := time.Now()
	if err := rp.Replay(context.Background(), 1, replayer.Side{Name: "x", URL: proxy.URL},
		[]store.Request{req}); err != nil {
		t.Fatal(err)
	}
	if time.Since(start) > 2*time.Second {
		t.Errorf("replay waited the whole window; should stop at the recorded count")
	}
	for i := 0; i < 100; i++ {
		sink.mu.Lock()
		n := len(sink.got)
		sink.mu.Unlock()
		if n > 0 {
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	sink.mu.Lock()
	defer sink.mu.Unlock()
	if len(sink.got) != 1 {
		t.Fatalf("recorded %d exchanges", len(sink.got))
	}
	return sv.got[1], sink.got[0]
}

func TestWebSocketRecordAndReplay(t *testing.T) {
	up := wsEcho()
	defer up.Close()
	sent := `[{"type":"text","data":"hi"},{"type":"text","data":"yo"}]`
	res, ex := recordThrough(t, up, store.Request{ID: 1, Session: "s", Method: "GET", URL: "/ws",
		Headers:  map[string]string{"upgrade": "websocket", "connection": "Upgrade"},
		Body:     []byte(sent),
		RespBody: []byte(`[{"type":"text","data":"a"},{"type":"text","data":"b"}]`)})
	want := `[{"type":"text","data":"echo:hi"},{"type":"text","data":"echo:yo"}]`
	if res.Status != 101 || string(res.Body) != want {
		t.Fatalf("replayed %d %s %s", res.Status, res.Body, res.Err)
	}
	if ex.Status != 101 || string(ex.Body) != sent || string(ex.RespBody) != want {
		t.Fatalf("recorded %d %s %s", ex.Status, ex.Body, ex.RespBody)
	}
}

func TestSSERecordAndReplay(t *testing.T) {
	up := sse()
	defer up.Close()
	res, ex := recordThrough(t, up, store.Request{ID: 1, Session: "s", Method: "GET", URL: "/events",
		RespBody: []byte("data: 1\n\ndata: 2\n\ndata: 3\n\n")})
	if wire.CountEvents(res.Body) != 3 || wire.CountEvents(ex.RespBody) != 3 {
		t.Fatalf("replayed %q recorded %q", res.Body, ex.RespBody)
	}
	var msgs []wire.Message
	if json.Unmarshal(ex.Body, &msgs) == nil && len(msgs) > 0 {
		t.Fatal("sse request body should stay as sent")
	}
}

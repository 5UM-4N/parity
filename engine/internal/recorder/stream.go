package recorder

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"sync"
	"time"

	"github.com/ThiruvarankanM/parity/engine/internal/store"
	"github.com/ThiruvarankanM/parity/engine/internal/wire"
)

// tap copies what passes through a long-lived body and records it when the body closes.
type tap struct {
	io.ReadCloser
	w        io.Writer
	max      int
	mu       sync.Mutex
	in, out  bytes.Buffer
	once     sync.Once
	finished func(in, out []byte)
}

func (t *tap) keep(b *bytes.Buffer, p []byte) {
	t.mu.Lock()
	defer t.mu.Unlock()
	if b.Len() < t.max {
		b.Write(p[:min(len(p), t.max-b.Len())])
	}
}

func (t *tap) Read(p []byte) (int, error) {
	n, err := t.ReadCloser.Read(p)
	t.keep(&t.in, p[:n])
	return n, err
}

func (t *tap) Write(p []byte) (int, error) {
	t.keep(&t.out, p)
	return t.w.Write(p)
}

func (t *tap) Close() error {
	t.once.Do(func() {
		t.mu.Lock()
		defer t.mu.Unlock()
		t.finished(bytes.Clone(t.in.Bytes()), bytes.Clone(t.out.Bytes()))
	})
	return t.ReadCloser.Close()
}

// tapStream records a WebSocket (as message lists) or SSE response once it ends.
func (rec *Recorder) tapStream(c *capture, resp *http.Response) bool {
	save := func(body, respBody []byte) {
		c.ex.Status = resp.StatusCode
		c.ex.RespHeaders = store.FlattenHeaders(resp.Header)
		c.ex.Body, c.ex.RespBody = body, respBody
		c.ex.Duration = time.Since(c.start)
		rec.sink.Save(c.ex)
	}
	if resp.StatusCode == http.StatusSwitchingProtocols {
		conn, ok := resp.Body.(io.ReadWriteCloser)
		if !ok {
			return true
		}
		resp.Body = &tap{ReadCloser: conn, w: conn, max: int(rec.maxBody),
			finished: func(in, out []byte) { save(messages(out), messages(in)) }}
		return true
	}
	if wire.IsEventStream(resp.Header) {
		resp.Body = &tap{ReadCloser: resp.Body, max: int(rec.maxBody),
			finished: func(in, _ []byte) { save(c.ex.Body, in) }}
		return true
	}
	return false
}

func messages(frames []byte) []byte {
	msgs := wire.ParseFrames(frames)
	if msgs == nil {
		msgs = []wire.Message{}
	}
	b, _ := json.Marshal(msgs)
	return b
}

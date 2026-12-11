package replayer

import (
	"bufio"
	"bytes"
	"context"
	"crypto/rand"
	"encoding/base64"
	"encoding/json"
	"io"
	"net"
	"net/http"
	"net/url"
	"strings"
	"time"

	"github.com/ThiruvarankanM/parity/engine/internal/store"
	"github.com/ThiruvarankanM/parity/engine/internal/wire"
)

// readEvents reads an SSE body until it has as many events as the recording, or the window ends.
func readEvents(body io.Reader, want int, max int64) []byte {
	var buf bytes.Buffer
	chunk := make([]byte, 4096)
	for int64(buf.Len()) < max {
		n, err := body.Read(chunk)
		buf.Write(chunk[:n])
		if err != nil || want > 0 && wire.CountEvents(buf.Bytes()) >= want {
			break
		}
	}
	return buf.Bytes()
}

// sendWS opens a WebSocket, sends the recorded client messages and collects the replies.
func (rp *Replayer) sendWS(ctx context.Context, base string, r store.Request, m *Mapper, jar Jar) store.Result {
	start := time.Now()
	fail := func(err error) store.Result { return store.Result{Err: err.Error(), Duration: time.Since(start)} }
	u, err := url.Parse(strings.TrimRight(base, "/") + m.Apply(r.URL))
	if err != nil {
		return fail(err)
	}
	conn, err := (&net.Dialer{Timeout: 5 * time.Second}).DialContext(ctx, "tcp", u.Host)
	if err != nil {
		return fail(err)
	}
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(rp.StreamWindow + 10*time.Second))

	req, _ := http.NewRequest("GET", u.String(), nil)
	for k, v := range r.Headers {
		switch {
		case k == "cookie":
			req.Header.Set(k, jar.Apply(m.Apply(v)))
		case !skipHeaders[k] && !strings.HasPrefix(k, "sec-websocket-"):
			req.Header.Set(k, m.Apply(v))
		}
	}
	key := make([]byte, 16)
	rand.Read(key)
	req.Header.Set("Upgrade", "websocket")
	req.Header.Set("Connection", "Upgrade")
	req.Header.Set("Sec-WebSocket-Key", base64.StdEncoding.EncodeToString(key))
	req.Header.Set("Sec-WebSocket-Version", "13")
	if p := r.Headers["sec-websocket-protocol"]; p != "" {
		req.Header.Set("Sec-WebSocket-Protocol", p)
	}
	if err := req.Write(conn); err != nil {
		return fail(err)
	}
	br := bufio.NewReader(conn)
	resp, err := http.ReadResponse(br, req)
	if err != nil {
		return fail(err)
	}
	res := store.Result{Status: resp.StatusCode, Headers: store.FlattenHeaders(resp.Header)}
	if resp.StatusCode != http.StatusSwitchingProtocols {
		res.Body, _ = io.ReadAll(io.LimitReader(resp.Body, rp.MaxBody))
		res.Duration = time.Since(start)
		return res
	}

	var sent, want []wire.Message
	json.Unmarshal(r.Body, &sent)
	json.Unmarshal(r.RespBody, &want)
	for _, msg := range sent {
		if msg.Type == "text" {
			msg.Data = m.Apply(msg.Data)
		}
		if err := wire.WriteFrame(conn, msg); err != nil {
			return fail(err)
		}
	}
	conn.SetReadDeadline(time.Now().Add(rp.StreamWindow))
	var raw []byte
	got := []wire.Message{}
	chunk := make([]byte, 4096)
	for int64(len(raw)) < rp.MaxBody {
		n, err := br.Read(chunk)
		raw = append(raw, chunk[:n]...)
		if msgs := wire.ParseFrames(raw); msgs != nil {
			got = msgs
		}
		if err != nil || len(want) > 0 && len(got) >= len(want) {
			break
		}
	}
	wire.WriteFrame(conn, wire.Message{Type: "close"})
	res.Body, _ = json.Marshal(got)
	res.Duration = time.Since(start)
	return res
}

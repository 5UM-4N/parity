package replayer

import (
	"bytes"
	"context"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"

	"github.com/ThiruvarankanM/parity/engine/internal/store"
	"github.com/ThiruvarankanM/parity/engine/internal/wire"
)

type Saver interface {
	SaveReplay(ctx context.Context, run, request int64, side string, res store.Result) error
}

type Resetter interface {
	Reset(ctx context.Context) error
}

type Side struct {
	Name  string
	URL   string
	Reset Resetter
	// State is a shell command that prints the side's data; it answers STATE steps.
	State string
}

type Replayer struct {
	Client  *http.Client
	Saver   Saver
	MaxBody int64
	// StreamWindow is how long to wait for SSE events or WebSocket replies.
	StreamWindow time.Duration
	// Progress is called after each session, if set.
	Progress func(side string, done, total int)
}

var skipHeaders = map[string]bool{
	"host": true, "content-length": true, "connection": true, "accept-encoding": true,
	"transfer-encoding": true, "keep-alive": true, "te": true, "upgrade": true,
}

func New(saver Saver) *Replayer {
	return &Replayer{
		Client: &http.Client{
			Timeout:   15 * time.Second,
			Transport: wire.New(),
			CheckRedirect: func(*http.Request, []*http.Request) error {
				return http.ErrUseLastResponse
			},
		},
		Saver:        saver,
		MaxBody:      4 << 20,
		StreamWindow: 2 * time.Second,
	}
}

// Sessions splits requests (sorted by session, seq) into ordered sessions.
func Sessions(reqs []store.Request) [][]store.Request {
	var out [][]store.Request
	for i, r := range reqs {
		if i == 0 || r.Session != reqs[i-1].Session {
			out = append(out, nil)
		}
		out[len(out)-1] = append(out[len(out)-1], r)
	}
	return out
}

func (rp *Replayer) Replay(ctx context.Context, run int64, side Side, reqs []store.Request) error {
	sessions := Sessions(reqs)
	for i, sess := range sessions {
		if err := ctx.Err(); err != nil {
			return err
		}
		if side.Reset != nil {
			if err := side.Reset.Reset(ctx); err != nil {
				return fmt.Errorf("reset %s before session %s: %w", side.Name, sess[0].Session, err)
			}
		}
		live := NewSession()
		for _, req := range sess {
			if req.Method == StateMethod {
				if err := rp.Saver.SaveReplay(ctx, run, req.ID, side.Name, dumpState(ctx, side.State)); err != nil {
					return fmt.Errorf("save state %d/%s: %w", req.ID, side.Name, err)
				}
				continue
			}
			res := rp.Step(ctx, side.URL, live, req)
			if err := rp.Saver.SaveReplay(ctx, run, req.ID, side.Name, res); err != nil {
				return fmt.Errorf("save replay %d/%s: %w", req.ID, side.Name, err)
			}
		}
		if rp.Progress != nil {
			rp.Progress(side.Name, i+1, len(sessions))
		}
	}
	return nil
}

// Session carries recorded-to-actual values and cookies from one request to the next.
type Session struct {
	m   *Mapper
	jar Jar
}

func NewSession() *Session { return &Session{m: NewMapper(), jar: Jar{}} }

// Step sends one request of a session and learns from its answer.
func (rp *Replayer) Step(ctx context.Context, base string, s *Session, req store.Request) store.Result {
	res := rp.send(ctx, base, req, s.m, s.jar)
	if res.Err == "" {
		s.m.Learn(req.RespBody, res.Body)
		s.m.LearnHeaders(req.RespHeaders, res.Headers)
		s.jar.Store(res.Headers["set-cookie"])
	}
	return res
}

func (rp *Replayer) send(ctx context.Context, base string, r store.Request, m *Mapper, jar Jar) store.Result {
	if wire.IsWebSocket(r.Headers) {
		return rp.sendWS(ctx, base, r, m, jar)
	}
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	body := r.Body
	// protobuf has length prefixes, so a swapped value of another length would corrupt it
	if !strings.HasPrefix(r.Headers["content-type"], "application/grpc") {
		body = []byte(m.Apply(string(r.Body)))
	}
	req, err := http.NewRequestWithContext(ctx, r.Method,
		strings.TrimRight(base, "/")+m.Apply(r.URL), bytes.NewReader(body))
	if err != nil {
		return store.Result{Err: err.Error()}
	}
	for k, v := range r.Headers {
		switch k = strings.ToLower(k); {
		case k == "cookie":
			req.Header.Set(k, jar.Apply(m.Apply(v)))
		case !skipHeaders[k]:
			req.Header.Set(k, m.Apply(v))
		}
	}
	start := time.Now()
	resp, err := rp.Client.Do(req)
	if err != nil {
		return store.Result{Err: err.Error(), Duration: time.Since(start)}
	}
	defer resp.Body.Close()
	var out []byte
	if wire.IsEventStream(resp.Header) {
		time.AfterFunc(rp.StreamWindow, cancel)
		out = readEvents(resp.Body, wire.CountEvents(r.RespBody), rp.MaxBody)
	} else {
		out, err = io.ReadAll(io.LimitReader(resp.Body, rp.MaxBody))
	}
	res := store.Result{
		Status:   resp.StatusCode,
		Headers:  wire.WithTrailers(store.FlattenHeaders(resp.Header), resp.Trailer),
		Body:     out,
		Duration: time.Since(start),
	}
	if err != nil {
		res.Err = "read body: " + err.Error()
	}
	return res
}

package recorder

import (
	"bytes"
	"context"
	"io"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"sync"
	"time"

	"github.com/ThiruvarankanM/parity/engine/internal/store"
	"github.com/ThiruvarankanM/parity/engine/internal/wire"
)

const SessionHeader = "X-Parity-Session"

type Sink interface {
	Save(store.Exchange)
}

type Recorder struct {
	proxy   *httputil.ReverseProxy
	sink    Sink
	maxBody int64

	mu   sync.Mutex
	seqs map[string]int
}

type ctxKey struct{}

type capture struct {
	ex    store.Exchange
	start time.Time
	skip  bool
}

func New(target *url.URL, sink Sink, maxBody int64) *Recorder {
	rec := &Recorder{sink: sink, maxBody: maxBody, seqs: map[string]int{}}
	rec.proxy = &httputil.ReverseProxy{
		Transport: wire.New(),
		Rewrite: func(pr *httputil.ProxyRequest) {
			pr.SetURL(target)
			pr.Out.Host = pr.In.Host
			// identity encoding so recorded bodies are readable
			pr.Out.Header.Del("Accept-Encoding")
		},
		ModifyResponse: rec.onResponse,
		ErrorHandler: func(w http.ResponseWriter, r *http.Request, err error) {
			log.Printf("upstream error %s %s: %v", r.Method, r.URL, err)
			w.WriteHeader(http.StatusBadGateway)
		},
	}
	return rec
}

func (rec *Recorder) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	session := r.Header.Get(SessionHeader)
	if session == "" {
		session = "anon"
	}
	r.Header.Del(SessionHeader)

	body, full, err := readLimited(r.Body, rec.maxBody)
	if err != nil {
		http.Error(w, "bad request body", http.StatusBadRequest)
		return
	}
	r.Body = body

	c := &capture{
		start: time.Now(),
		skip:  !full.complete,
		ex: store.Exchange{
			Session: session,
			Seq:     rec.next(session),
			Method:  r.Method,
			URL:     r.URL.RequestURI(),
			Headers: store.FlattenHeaders(r.Header),
			Body:    full.data,
		},
	}
	rec.proxy.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), ctxKey{}, c)))
}

func (rec *Recorder) onResponse(resp *http.Response) error {
	c, _ := resp.Request.Context().Value(ctxKey{}).(*capture)
	if c == nil || c.skip && resp.StatusCode == http.StatusSwitchingProtocols {
		return nil
	}
	if rec.tapStream(c, resp) {
		return nil
	}
	body, full, err := readLimited(resp.Body, rec.maxBody)
	if err != nil {
		return err
	}
	resp.Body = body
	if c.skip || !full.complete {
		log.Printf("skip recording %s %s: body over %d bytes", c.ex.Method, c.ex.URL, rec.maxBody)
		return nil
	}
	c.ex.Status = resp.StatusCode
	c.ex.RespHeaders = wire.WithTrailers(store.FlattenHeaders(resp.Header), resp.Trailer)
	c.ex.RespBody = full.data
	c.ex.Duration = time.Since(c.start)
	rec.sink.Save(c.ex)
	return nil
}

func (rec *Recorder) next(session string) int {
	rec.mu.Lock()
	defer rec.mu.Unlock()
	n := rec.seqs[session]
	rec.seqs[session] = n + 1
	return n
}

type peeked struct {
	data     []byte
	complete bool
}

// readLimited buffers up to max bytes and returns a body that still yields everything.
func readLimited(rc io.ReadCloser, max int64) (io.ReadCloser, peeked, error) {
	if rc == nil || rc == http.NoBody {
		return http.NoBody, peeked{complete: true}, nil
	}
	buf, err := io.ReadAll(io.LimitReader(rc, max+1))
	if err != nil {
		return nil, peeked{}, err
	}
	if int64(len(buf)) <= max {
		rc.Close()
		return io.NopCloser(bytes.NewReader(buf)), peeked{data: buf, complete: true}, nil
	}
	return struct {
		io.Reader
		io.Closer
	}{io.MultiReader(bytes.NewReader(buf), rc), rc}, peeked{}, nil
}

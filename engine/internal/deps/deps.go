package deps

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"io"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"strings"
	"sync"

	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

type Saver interface {
	SaveDepCall(ctx context.Context, recording int64, c store.DepCall) error
}

var skip = map[string]bool{"content-length": true, "transfer-encoding": true, "connection": true,
	"date": true}

// Recorder forwards calls to the real outside API and saves each exchange.
func Recorder(name string, upstream *url.URL, st Saver, recording int64) http.Handler {
	p := httputil.NewSingleHostReverseProxy(upstream)
	base := p.Director
	p.Director = func(r *http.Request) {
		base(r)
		r.Host = upstream.Host
		r.Header.Del("Accept-Encoding")
	}
	p.ModifyResponse = func(resp *http.Response) error {
		body, err := io.ReadAll(resp.Body)
		resp.Body.Close()
		if err != nil {
			return err
		}
		resp.Body = io.NopCloser(bytes.NewReader(body))
		req := resp.Request
		reqBody, _ := req.Context().Value(bodyKey{}).([]byte)
		c := store.DepCall{Dep: name, Method: req.Method, URL: req.URL.RequestURI(), Body: reqBody,
			Status: resp.StatusCode, RespHeaders: store.FlattenHeaders(resp.Header), RespBody: body}
		if err := st.SaveDepCall(context.Background(), recording, c); err != nil {
			log.Printf("%s: save: %v", name, err)
		}
		return nil
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		r.Body = io.NopCloser(bytes.NewReader(body))
		p.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), bodyKey{}, body)))
	})
}

type bodyKey struct{}

// Mock answers calls from the recording: exact method, url and body first, then
// method and path; repeated calls walk through the recorded answers and wrap around.
type Mock struct {
	mu    sync.Mutex
	calls map[string][]store.DepCall
	next  map[string]int
}

func NewMock(calls []store.DepCall) *Mock {
	m := &Mock{calls: map[string][]store.DepCall{}, next: map[string]int{}}
	for _, c := range calls {
		for _, k := range keys(c.Dep, c.Method, c.URL, c.Body) {
			m.calls[k] = append(m.calls[k], c)
		}
	}
	return m
}

func keys(dep, method, uri string, body []byte) []string {
	sum := sha256.Sum256(body)
	path, _, _ := strings.Cut(uri, "?")
	return []string{dep + " " + method + " " + uri + " " + hex.EncodeToString(sum[:8]),
		dep + " " + method + " " + path}
}

func (m *Mock) Handler(dep string) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		c, ok := m.pick(keys(dep, r.Method, r.URL.RequestURI(), body))
		if !ok {
			w.Header().Set("X-Parity-Mock", "miss")
			http.Error(w, "parity: no recorded call for "+r.Method+" "+r.URL.RequestURI(),
				http.StatusBadGateway)
			return
		}
		for k, v := range c.RespHeaders {
			if !skip[k] {
				for _, line := range strings.Split(v, "\n") {
					w.Header().Add(k, line)
				}
			}
		}
		w.WriteHeader(c.Status)
		w.Write(c.RespBody)
	})
}

func (m *Mock) pick(keys []string) (store.DepCall, bool) {
	m.mu.Lock()
	defer m.mu.Unlock()
	for _, k := range keys {
		if list := m.calls[k]; len(list) > 0 {
			i := m.next[k] % len(list)
			m.next[k] = i + 1
			return list[i], true
		}
	}
	return store.DepCall{}, false
}

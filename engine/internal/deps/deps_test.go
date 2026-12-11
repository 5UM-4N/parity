package deps

import (
	"context"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"sync"
	"testing"

	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

type memory struct {
	mu    sync.Mutex
	calls []store.DepCall
}

func (m *memory) SaveDepCall(_ context.Context, _ int64, c store.DepCall) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.calls = append(m.calls, c)
	return nil
}

func get(t *testing.T, method, u, body string) (int, string) {
	t.Helper()
	req, _ := http.NewRequest(method, u, strings.NewReader(body))
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	b, _ := io.ReadAll(resp.Body)
	return resp.StatusCode, string(b)
}

func TestRecordThenMock(t *testing.T) {
	n := 0
	real := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		n++
		b, _ := io.ReadAll(r.Body)
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"charge":` + string(rune('0'+n)) + `,"amount":` + string(b) + `}`))
	}))
	defer real.Close()
	u, _ := url.Parse(real.URL)
	mem := &memory{}
	rec := httptest.NewServer(Recorder("pay", u, mem, 1))
	get(t, "POST", rec.URL+"/v1/charges", "100")
	get(t, "POST", rec.URL+"/v1/charges", "250")
	rec.Close()
	if len(mem.calls) != 2 || mem.calls[1].URL != "/v1/charges" || string(mem.calls[1].Body) != "250" {
		t.Fatalf("recorded %+v", mem.calls)
	}

	mock := httptest.NewServer(NewMock(mem.calls).Handler("pay"))
	defer mock.Close()
	if _, b := get(t, "POST", mock.URL+"/v1/charges", "250"); b != `{"charge":2,"amount":250}` {
		t.Fatalf("exact match gave %s", b)
	}
	// unknown body falls back to method and path, in order
	if _, b := get(t, "POST", mock.URL+"/v1/charges", "999"); b != `{"charge":1,"amount":100}` {
		t.Fatalf("path match gave %s", b)
	}
	if code, _ := get(t, "GET", mock.URL+"/v1/refunds", ""); code != http.StatusBadGateway {
		t.Fatalf("miss gave %d", code)
	}
	if n != 2 {
		t.Fatalf("mock reached the real API: %d calls", n)
	}
}

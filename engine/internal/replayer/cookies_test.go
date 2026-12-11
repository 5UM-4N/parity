package replayer_test

import (
	"context"
	"fmt"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"

	"github.com/ThiruvarankanM/parity/engine/internal/replayer"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

// fake web app: login sets a session cookie, the form page holds a CSRF token
func cookieService() *httptest.Server {
	var mu sync.Mutex
	n := 0
	sid, csrf := "", ""
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		c, _ := r.Cookie("sid")
		switch r.URL.Path {
		case "/login":
			n++
			sid, csrf = fmt.Sprintf("live-sid-%d", n), fmt.Sprintf("live-csrf-%d", n)
			http.SetCookie(w, &http.Cookie{Name: "sid", Value: sid, Path: "/"})
		case "/form":
			if c == nil || c.Value != sid {
				w.WriteHeader(401)
				return
			}
			fmt.Fprintf(w, `<form><input type="hidden" name="csrf_token" value="%s"></form>`, csrf)
		case "/post":
			if c == nil || c.Value != sid || r.FormValue("csrf_token") != csrf {
				w.WriteHeader(403)
				return
			}
			w.WriteHeader(201)
		}
	}))
}

func TestReplayCarriesCookiesAndCSRF(t *testing.T) {
	srv := cookieService()
	defer srv.Close()
	reqs := []store.Request{
		{ID: 1, Session: "s", Seq: 0, Method: "POST", URL: "/login",
			RespHeaders: map[string]string{"set-cookie": "sid=rec-sid-1; Path=/"}},
		{ID: 2, Session: "s", Seq: 1, Method: "GET", URL: "/form",
			Headers:  map[string]string{"cookie": "theme=dark; sid=rec-sid-1"},
			RespBody: []byte(`<input type="hidden" name="csrf_token" value="rec-csrf-1">`)},
		{ID: 3, Session: "s", Seq: 2, Method: "POST", URL: "/post",
			Headers: map[string]string{"cookie": "sid=rec-sid-1",
				"content-type": "application/x-www-form-urlencoded"},
			Body: []byte("csrf_token=rec-csrf-1&msg=hi")},
	}
	saver := &memSaver{got: map[int64]store.Result{}}
	rp := replayer.New(saver)
	if err := rp.Replay(context.Background(), 1, replayer.Side{Name: "x", URL: srv.URL}, reqs); err != nil {
		t.Fatal(err)
	}
	if s := saver.got[2].Status; s != 200 {
		t.Fatalf("form status %d, cookie not swapped", s)
	}
	if s := saver.got[3].Status; s != 201 {
		t.Fatalf("post status %d, csrf not mapped", s)
	}
}

func TestJarApplyKeepsOtherCookies(t *testing.T) {
	j := replayer.Jar{}
	j.Store("sid=new; Path=/; Expires=Wed, 21 Oct 2026 07:28:00 GMT\nlang=en")
	if got := j.Apply("theme=dark; sid=old"); got != "theme=dark; sid=new" {
		t.Fatal(got)
	}
}

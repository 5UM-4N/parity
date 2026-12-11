package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"strings"
	"syscall"

	"github.com/ThiruvarankanM/parity/engine/internal/deps"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

type depFlags []string

func (d *depFlags) String() string     { return strings.Join(*d, " ") }
func (d *depFlags) Set(v string) error { *d = append(*d, v); return nil }

func main() {
	mode := flag.String("mode", "mock", "record (proxy to the real API and save) or mock (answer from the recording)")
	storeURL := flag.String("store", os.Getenv("PARITY_STORE"), "parity store postgres url")
	name := flag.String("recording", "", "recording name (record mode)")
	runID := flag.Int64("run", 0, "run id whose recording to answer from (mock mode)")
	targetName := flag.String("target-name", "realworld", "target label")
	var list depFlags
	flag.Var(&list, "dep", "name=listen,upstream-url (repeatable)")
	flag.Parse()
	if *storeURL == "" || len(list) == 0 || (*name == "" && *runID == 0) {
		log.Fatal("-store, -dep and -recording or -run are required")
	}

	ctx := context.Background()
	st, err := store.Open(ctx, *storeURL)
	if err != nil {
		log.Fatal(err)
	}
	defer st.Close()
	var rec int64
	if *runID != 0 {
		r, err := st.Run(ctx, *runID)
		if err != nil {
			log.Fatal(err)
		}
		rec = r.RecordingID
	} else if rec, err = st.EnsureRecording(ctx, *name, *targetName); err != nil {
		log.Fatal(err)
	}
	var mock *deps.Mock
	if *mode == "mock" {
		calls, err := st.DepCalls(ctx, rec)
		if err != nil {
			log.Fatal(err)
		}
		mock = deps.NewMock(calls)
		log.Printf("mocking with %d recorded calls", len(calls))
	}

	var servers []*http.Server
	for _, d := range list {
		dep, rest, _ := strings.Cut(d, "=")
		listen, upstream, ok := strings.Cut(rest, ",")
		if !ok {
			log.Fatal(fmt.Errorf("want name=listen,url, got %q", d))
		}
		var h http.Handler
		if mock != nil {
			h = mock.Handler(dep)
		} else {
			u, err := url.Parse(upstream)
			if err != nil {
				log.Fatal(err)
			}
			h = deps.Recorder(dep, u, st, rec)
		}
		srv := &http.Server{Addr: listen, Handler: h}
		servers = append(servers, srv)
		go func() {
			if err := srv.ListenAndServe(); err != http.ErrServerClosed {
				log.Fatal(err)
			}
		}()
		log.Printf("%s %s on %s", *mode, dep, listen)
	}

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	<-stop
	for _, s := range servers {
		s.Shutdown(ctx)
	}
}

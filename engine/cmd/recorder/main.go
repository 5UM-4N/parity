package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"log"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"github.com/ThiruvarankanM/parity/engine/internal/recorder"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
	"github.com/ThiruvarankanM/parity/engine/internal/wire"
)

type targetFlags []recorder.Target

func (t *targetFlags) String() string { return fmt.Sprint(*t) }

func (t *targetFlags) Set(v string) error {
	name, u, ok := strings.Cut(v, "=")
	if !ok {
		return fmt.Errorf("want name=url, got %q", v)
	}
	*t = append(*t, recorder.Target{Name: name, URL: u})
	return nil
}

func main() {
	listen := flag.String("listen", ":3100", "address to listen on")
	target := flag.String("target", "http://localhost:3101", "service to record")
	storeURL := flag.String("store", os.Getenv("PARITY_STORE"), "parity store postgres url")
	name := flag.String("recording", "", "recording name")
	targetName := flag.String("target-name", "realworld", "target label")
	shadowRun := flag.Int64("shadow-run", 0, "run id to save shadow answers in")
	shadowWrites := flag.Bool("shadow-writes", false, "mirror writes too, not only GET/HEAD/OPTIONS")
	var shadows targetFlags
	flag.Var(&shadows, "shadow", "name=url of a service to mirror live requests to (repeatable)")
	maxBody := flag.Int64("max-body", 1<<20, "skip exchanges with bodies larger than this")
	flag.Parse()

	if *name == "" || *storeURL == "" {
		log.Fatal("-recording and -store (or PARITY_STORE) are required")
	}
	u, err := url.Parse(*target)
	if err != nil {
		log.Fatal(err)
	}

	ctx := context.Background()
	st, err := store.Open(ctx, *storeURL)
	if err != nil {
		log.Fatal(err)
	}
	defer st.Close()
	rec, err := st.EnsureRecording(ctx, *name, *targetName)
	if err != nil {
		log.Fatal(err)
	}

	sink := recorder.NewStoreSink(st, rec, 1024)
	if *shadowRun != 0 {
		sink.Shadow = recorder.NewShadow(*shadowRun, shadows, st)
		sink.Shadow.Writes = *shadowWrites
		log.Printf("shadowing to %v as run %d", shadows, *shadowRun)
	}
	srv := &http.Server{Addr: *listen, Handler: recorder.New(u, sink, *maxBody),
		Protocols: wire.ServerProtocols()}

	go func() {
		stop := make(chan os.Signal, 1)
		signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
		<-stop
		shut, cancel := context.WithTimeout(ctx, 10*time.Second)
		defer cancel()
		srv.Shutdown(shut)
	}()

	log.Printf("recording %s -> %s as %q", *listen, *target, *name)
	if err := srv.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
		log.Fatal(err)
	}
	saved, failed := sink.Close()
	log.Printf("done: %d saved, %d failed", saved, failed)
}

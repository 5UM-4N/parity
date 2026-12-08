package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"os"
	"os/signal"
	"strings"

	"github.com/ThiruvarankanM/parity/engine/internal/replayer"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

type sideFlags map[string][2]string

func (s sideFlags) String() string { return fmt.Sprint(map[string][2]string(s)) }

// Set parses name=url,dburl
func (s sideFlags) Set(v string) error {
	name, rest, ok := strings.Cut(v, "=")
	url, db, ok2 := strings.Cut(rest, ",")
	if !ok || !ok2 || name == "" || url == "" || db == "" {
		return fmt.Errorf("want name=url,dburl, got %q", v)
	}
	s[name] = [2]string{url, db}
	return nil
}

func main() {
	storeURL := flag.String("store", os.Getenv("PARITY_STORE"), "parity store postgres url")
	runID := flag.Int64("run", 0, "run id (created by the parity cli)")
	resetPath := flag.String("reset", "", "SQL script that truncates and reseeds the target db")
	sides := sideFlags{}
	flag.Var(sides, "side", "side definition name=url,dburl (repeatable)")
	flag.Parse()

	if *storeURL == "" || *runID == 0 || *resetPath == "" {
		log.Fatal("-store, -run and -reset are required")
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()

	st, err := store.Open(ctx, *storeURL)
	if err != nil {
		log.Fatal(err)
	}
	defer st.Close()

	if err := run(ctx, st, *runID, *resetPath, sides); err != nil {
		st.SetRunStatus(context.Background(), *runID, "failed")
		log.Fatal(err)
	}
	if err := st.SetRunStatus(ctx, *runID, "replayed"); err != nil {
		log.Fatal(err)
	}
}

func run(ctx context.Context, st *store.Store, id int64, resetPath string, sides sideFlags) error {
	r, err := st.Run(ctx, id)
	if err != nil {
		return err
	}
	reqs, err := st.Requests(ctx, r.RecordingID)
	if err != nil {
		return err
	}
	rp := replayer.New(st)
	rp.Progress = func(side string, done, total int) {
		if done == total || done%10 == 0 {
			log.Printf("%s: %d/%d sessions", side, done, total)
		}
	}
	for _, name := range r.Sides {
		// old2 replays against the same service as old
		def, ok := sides[strings.TrimRight(name, "0123456789")]
		if !ok {
			return fmt.Errorf("no -side definition for %q", name)
		}
		reset, err := replayer.NewSQLReset(ctx, def[1], resetPath)
		if err != nil {
			return fmt.Errorf("connect %s db: %w", name, err)
		}
		err = rp.Replay(ctx, id, replayer.Side{Name: name, URL: def[0], Reset: reset}, reqs)
		reset.Close()
		if err != nil {
			return err
		}
	}
	log.Printf("run %d: replayed %d requests on %v", id, len(reqs), r.Sides)
	return nil
}

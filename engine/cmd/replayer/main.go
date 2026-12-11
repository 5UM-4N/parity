package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"os"
	"os/signal"
	"strings"
	"time"

	"github.com/ThiruvarankanM/parity/engine/internal/replayer"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

type sideFlags map[string][2]string

func (s sideFlags) String() string { return fmt.Sprint(map[string][2]string(s)) }

// Set parses name=url,dburl or name=url,cmd:<shell command>
func (s sideFlags) Set(v string) error {
	name, rest, ok := strings.Cut(v, "=")
	url, db, ok2 := strings.Cut(rest, ",")
	if !ok || !ok2 || name == "" || url == "" || db == "" {
		return fmt.Errorf("want name=url,dburl, got %q", v)
	}
	s[name] = [2]string{url, db}
	return nil
}

type stateFlags map[string]string

func (s stateFlags) String() string { return fmt.Sprint(map[string]string(s)) }

func (s stateFlags) Set(v string) error {
	name, cmd, ok := strings.Cut(v, "=")
	if !ok {
		return fmt.Errorf("want name=command, got %q", v)
	}
	s[name] = cmd
	return nil
}

func main() {
	storeURL := flag.String("store", os.Getenv("PARITY_STORE"), "parity store postgres url")
	runID := flag.Int64("run", 0, "run id (created by the parity cli)")
	resetPath := flag.String("reset", "", "SQL script that truncates and reseeds the target db (sides that use a db url)")
	sides := sideFlags{}
	flag.Var(sides, "side", "side definition name=url,dburl or name=url,cmd:<reset command> (repeatable)")
	states := stateFlags{}
	flag.Var(states, "state", "name=command that prints the side's data after each session (repeatable)")
	window := flag.Duration("stream-window", 2*time.Second, "how long to collect SSE events or WebSocket replies")
	flag.Parse()

	if *storeURL == "" || *runID == 0 {
		log.Fatal("-store and -run are required")
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()

	st, err := store.Open(ctx, *storeURL)
	if err != nil {
		log.Fatal(err)
	}
	defer st.Close()

	if err := run(ctx, st, *runID, *resetPath, sides, states, *window); err != nil {
		st.SetRunStatus(context.Background(), *runID, "failed")
		log.Fatal(err)
	}
	if err := st.SetRunStatus(ctx, *runID, "replayed"); err != nil {
		log.Fatal(err)
	}
}

func run(ctx context.Context, st *store.Store, id int64, resetPath string, sides sideFlags, states stateFlags, window time.Duration) error {
	r, err := st.Run(ctx, id)
	if err != nil {
		return err
	}
	reqs, err := st.Requests(ctx, r.RecordingID)
	if err != nil {
		return err
	}
	rp := replayer.New(st)
	rp.StreamWindow = window
	rp.Progress = func(side string, done, total int) {
		if done == total || done%10 == 0 {
			log.Printf("%s: %d/%d sessions", side, done, total)
		}
	}
	for _, name := range r.Sides {
		// old2 replays against the same service as old
		base := strings.TrimRight(name, "0123456789")
		def, ok := sides[base]
		if !ok {
			return fmt.Errorf("no -side definition for %q", name)
		}
		side := replayer.Side{Name: name, URL: def[0], State: states[base]}
		if cmd, ok := strings.CutPrefix(def[1], "cmd:"); ok {
			side.Reset = replayer.CmdReset{Cmd: cmd}
			err = rp.Replay(ctx, id, side, reqs)
		} else {
			err = replaySQL(ctx, rp, id, side, def[1], resetPath, reqs)
		}
		if err != nil {
			return err
		}
	}
	log.Printf("run %d: replayed %d requests on %v", id, len(reqs), r.Sides)
	return nil
}

func replaySQL(ctx context.Context, rp *replayer.Replayer, id int64, side replayer.Side, dbURL, resetPath string, reqs []store.Request) error {
	if resetPath == "" {
		return fmt.Errorf("side %s uses a db url, so -reset is required", side.Name)
	}
	reset, err := replayer.NewSQLReset(ctx, dbURL, resetPath)
	if err != nil {
		return fmt.Errorf("connect %s db: %w", side.Name, err)
	}
	defer reset.Close()
	side.Reset = reset
	return rp.Replay(ctx, id, side, reqs)
}

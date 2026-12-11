package replayer

import (
	"bytes"
	"context"
	"os/exec"
	"strings"
	"time"

	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

// StateMethod marks a step that dumps the database instead of sending a request.
const StateMethod = "STATE"

func dumpState(ctx context.Context, cmd string) store.Result {
	if cmd == "" {
		return store.Result{Err: "no state command for this side"}
	}
	start := time.Now()
	var out, errb bytes.Buffer
	c := exec.CommandContext(ctx, "sh", "-c", cmd)
	c.Stdout, c.Stderr = &out, &errb
	if err := c.Run(); err != nil {
		return store.Result{Err: strings.TrimSpace(err.Error() + ": " + errb.String()),
			Duration: time.Since(start)}
	}
	return store.Result{Status: 200, Headers: map[string]string{"content-type": "application/json"},
		Body: out.Bytes(), Duration: time.Since(start)}
}

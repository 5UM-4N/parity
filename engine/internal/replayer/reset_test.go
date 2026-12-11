package replayer_test

import (
	"context"
	"os"
	"path/filepath"
	"testing"

	"github.com/ThiruvarankanM/parity/engine/internal/replayer"
	"github.com/ThiruvarankanM/parity/engine/internal/testdb"
)

func TestSQLResetRunsMultiStatementScript(t *testing.T) {
	st, url := testdb.New(t, "parity_go_reset")
	ctx := context.Background()
	if err := st.Exec(ctx, "CREATE TABLE t (id serial PRIMARY KEY, v text)"); err != nil {
		t.Fatal(err)
	}
	script := filepath.Join(t.TempDir(), "reset.sql")
	os.WriteFile(script, []byte(`
		TRUNCATE t RESTART IDENTITY;
		INSERT INTO t (v) VALUES ('a'), ('b');
	`), 0o644)

	r, err := replayer.NewSQLReset(ctx, url, script)
	if err != nil {
		t.Fatal(err)
	}
	defer r.Close()
	st.Exec(ctx, "INSERT INTO t (v) VALUES ('junk')")
	for i := 0; i < 2; i++ {
		if err := r.Reset(ctx); err != nil {
			t.Fatal(err)
		}
	}
	if err := st.Exec(ctx, "DO $$ BEGIN IF (SELECT count(*) FROM t) <> 2 OR (SELECT max(id) FROM t) <> 2 THEN RAISE 'bad reset'; END IF; END $$"); err != nil {
		t.Fatal(err)
	}
}

func TestCmdResetRunsCommand(t *testing.T) {
	out := filepath.Join(t.TempDir(), "touched")
	if err := (replayer.CmdReset{Cmd: "echo hi > " + out}).Reset(context.Background()); err != nil {
		t.Fatal(err)
	}
	if b, err := os.ReadFile(out); err != nil || string(b) != "hi\n" {
		t.Fatalf("%q %v", b, err)
	}
	if (replayer.CmdReset{Cmd: "exit 3"}).Reset(context.Background()) == nil {
		t.Fatal("want error from failing command")
	}
}

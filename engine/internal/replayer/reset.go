package replayer

import (
	"context"
	"os"
	"os/exec"

	"github.com/jackc/pgx/v5"
)

// SQLReset truncates and reseeds a target database by running a SQL script.
type SQLReset struct {
	conn *pgx.Conn
	sql  string
}

func NewSQLReset(ctx context.Context, dbURL, scriptPath string) (*SQLReset, error) {
	sql, err := os.ReadFile(scriptPath)
	if err != nil {
		return nil, err
	}
	conn, err := pgx.Connect(ctx, dbURL)
	if err != nil {
		return nil, err
	}
	return &SQLReset{conn: conn, sql: string(sql)}, nil
}

func (r *SQLReset) Reset(ctx context.Context) error {
	// simple protocol allows a multi-statement script
	_, err := r.conn.PgConn().Exec(ctx, r.sql).ReadAll()
	return err
}

func (r *SQLReset) Close() { r.conn.Close(context.Background()) }

// CmdReset runs a shell command, e.g. one that restarts the service with empty data.
type CmdReset struct{ Cmd string }

func (r CmdReset) Reset(ctx context.Context) error {
	c := exec.CommandContext(ctx, "sh", "-c", r.Cmd)
	c.Stdout, c.Stderr = os.Stderr, os.Stderr
	return c.Run()
}

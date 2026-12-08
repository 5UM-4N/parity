package testdb

import (
	"context"
	"os"
	"path/filepath"
	"runtime"
	"testing"

	"github.com/jackc/pgx/v5"

	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

func base() string {
	if v := os.Getenv("PARITY_TEST_PG"); v != "" {
		return v
	}
	return "postgresql://postgres@localhost:55432"
}

func schemaPath() string {
	_, file, _, _ := runtime.Caller(0)
	return filepath.Join(filepath.Dir(file), "..", "..", "..", "store", "schema.sql")
}

// New creates a fresh database with the store schema, or skips the test.
func New(t *testing.T, name string) (*store.Store, string) {
	t.Helper()
	ctx := context.Background()
	admin, err := pgx.Connect(ctx, base()+"/postgres")
	if err != nil {
		t.Skip("no postgres for tests:", err)
	}
	defer admin.Close(ctx)
	if _, err := admin.Exec(ctx, "DROP DATABASE IF EXISTS "+name+" WITH (FORCE)"); err != nil {
		t.Fatal(err)
	}
	if _, err := admin.Exec(ctx, "CREATE DATABASE "+name); err != nil {
		t.Fatal(err)
	}
	url := base() + "/" + name
	s, err := store.Open(ctx, url)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.Close)
	sql, err := os.ReadFile(schemaPath())
	if err != nil {
		t.Fatal(err)
	}
	if err := s.Exec(ctx, string(sql)); err != nil {
		t.Fatal(err)
	}
	return s, url
}

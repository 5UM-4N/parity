package store

import (
	"context"
	"errors"
	"net/http"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

type Exchange struct {
	Session     string
	Seq         int
	Method      string
	URL         string
	Headers     map[string]string
	Body        []byte
	Status      int
	RespHeaders map[string]string
	RespBody    []byte
	Duration    time.Duration
}

type Request struct {
	ID      int64
	Session string
	Seq     int
	Method  string
	URL     string
	Headers map[string]string
	Body    []byte
	// recorded response, used for value mapping
	Status      int
	RespHeaders map[string]string
	RespBody    []byte
}

type Result struct {
	Status   int
	Headers  map[string]string
	Body     []byte
	Duration time.Duration
	Err      string
}

type Run struct {
	ID          int64
	RecordingID int64
	Sides       []string
	BaselineRun *int64
}

type Store struct {
	pool *pgxpool.Pool
}

func Open(ctx context.Context, url string) (*Store, error) {
	pool, err := pgxpool.New(ctx, url)
	if err != nil {
		return nil, err
	}
	if err := pool.Ping(ctx); err != nil {
		pool.Close()
		return nil, err
	}
	return &Store{pool: pool}, nil
}

func (s *Store) Close() { s.pool.Close() }

func (s *Store) Exec(ctx context.Context, sql string) error {
	_, err := s.pool.Exec(ctx, sql)
	return err
}

func (s *Store) EnsureRecording(ctx context.Context, name, target string) (int64, error) {
	var id int64
	err := s.pool.QueryRow(ctx,
		`INSERT INTO recordings (name, target) VALUES ($1, $2)
		 ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name RETURNING id`,
		name, target).Scan(&id)
	return id, err
}

func (s *Store) SaveExchange(ctx context.Context, recording int64, ex Exchange) (int64, error) {
	var id int64
	err := s.pool.QueryRow(ctx,
		`INSERT INTO requests (recording_id, session, seq, method, url, headers, body,
		  status, resp_headers, resp_body, duration_ms)
		 VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11) RETURNING id`,
		recording, ex.Session, ex.Seq, ex.Method, ex.URL, nonNil(ex.Headers), nonNilB(ex.Body),
		ex.Status, nonNil(ex.RespHeaders), nonNilB(ex.RespBody), ms(ex.Duration)).Scan(&id)
	return id, err
}

func (s *Store) Requests(ctx context.Context, recording int64) ([]Request, error) {
	rows, err := s.pool.Query(ctx,
		`SELECT id, session, seq, method, url, headers, body, status, resp_headers, resp_body
		 FROM requests WHERE recording_id = $1 ORDER BY session, seq`, recording)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, func(r pgx.CollectableRow) (Request, error) {
		var q Request
		err := r.Scan(&q.ID, &q.Session, &q.Seq, &q.Method, &q.URL, &q.Headers, &q.Body,
			&q.Status, &q.RespHeaders, &q.RespBody)
		return q, err
	})
}

type DepCall struct {
	Dep         string
	Method      string
	URL         string
	Body        []byte
	Status      int
	RespHeaders map[string]string
	RespBody    []byte
}

func (s *Store) SaveDepCall(ctx context.Context, recording int64, c DepCall) error {
	_, err := s.pool.Exec(ctx,
		`INSERT INTO dep_calls (recording_id, dep, method, url, body, status, resp_headers, resp_body)
		 VALUES ($1, $2, $3, $4, $5, $6, $7, $8)`,
		recording, c.Dep, c.Method, c.URL, nonNilB(c.Body), c.Status, nonNil(c.RespHeaders),
		nonNilB(c.RespBody))
	return err
}

func (s *Store) DepCalls(ctx context.Context, recording int64) ([]DepCall, error) {
	rows, err := s.pool.Query(ctx,
		`SELECT dep, method, url, body, status, resp_headers, resp_body
		 FROM dep_calls WHERE recording_id = $1 ORDER BY id`, recording)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, func(r pgx.CollectableRow) (DepCall, error) {
		var c DepCall
		err := r.Scan(&c.Dep, &c.Method, &c.URL, &c.Body, &c.Status, &c.RespHeaders, &c.RespBody)
		return c, err
	})
}

func (s *Store) Run(ctx context.Context, id int64) (Run, error) {
	r := Run{ID: id}
	err := s.pool.QueryRow(ctx,
		`SELECT recording_id, sides, baseline_run FROM runs WHERE id = $1`, id).
		Scan(&r.RecordingID, &r.Sides, &r.BaselineRun)
	if errors.Is(err, pgx.ErrNoRows) {
		return r, errors.New("run not found")
	}
	return r, err
}

func (s *Store) SaveReplay(ctx context.Context, run, request int64, side string, res Result) error {
	_, err := s.pool.Exec(ctx,
		`INSERT INTO replays (run_id, request_id, side, status, headers, body, duration_ms, error)
		 VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
		 ON CONFLICT (run_id, request_id, side) DO UPDATE SET status = EXCLUDED.status,
		   headers = EXCLUDED.headers, body = EXCLUDED.body,
		   duration_ms = EXCLUDED.duration_ms, error = EXCLUDED.error`,
		run, request, side, res.Status, nonNil(res.Headers), nonNilB(res.Body),
		ms(res.Duration), res.Err)
	return err
}

func (s *Store) SetRunStatus(ctx context.Context, run int64, status string) error {
	_, err := s.pool.Exec(ctx, `UPDATE runs SET status = $1 WHERE id = $2`, status, run)
	return err
}

// FlattenHeaders lowercases names and joins repeated values; Set-Cookie by newline,
// since cookie dates contain commas.
func FlattenHeaders(h http.Header) map[string]string {
	out := make(map[string]string, len(h))
	for k, v := range h {
		k = strings.ToLower(k)
		sep := ", "
		if k == "set-cookie" {
			sep = "\n"
		}
		out[k] = strings.Join(v, sep)
	}
	return out
}

func nonNil(m map[string]string) map[string]string {
	if m == nil {
		return map[string]string{}
	}
	return m
}

func nonNilB(b []byte) []byte {
	if b == nil {
		return []byte{}
	}
	return b
}

func ms(d time.Duration) float64 { return float64(d.Microseconds()) / 1000 }

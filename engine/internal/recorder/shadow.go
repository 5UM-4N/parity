package recorder

import (
	"context"

	"github.com/ThiruvarankanM/parity/engine/internal/replayer"
	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

var safe = map[string]bool{"GET": true, "HEAD": true, "OPTIONS": true}

type Target struct{ Name, URL string }

// Shadow mirrors each recorded live request to other services and saves their answers,
// next to the live answer as side "old", as replays of one run.
type Shadow struct {
	Run     int64
	Targets []Target
	// Writes mirrors POST, PUT, PATCH and DELETE too; leave off when old and new share data.
	Writes   bool
	rp       *replayer.Replayer
	sessions map[string]*replayer.Session
}

func NewShadow(run int64, targets []Target, saver replayer.Saver) *Shadow {
	return &Shadow{Run: run, Targets: targets, rp: replayer.New(saver),
		sessions: map[string]*replayer.Session{}}
}

func (s *Shadow) mirror(ctx context.Context, id int64, ex store.Exchange) error {
	if !s.Writes && !safe[ex.Method] {
		return nil
	}
	live := store.Result{Status: ex.Status, Headers: ex.RespHeaders, Body: ex.RespBody,
		Duration: ex.Duration}
	if err := s.rp.Saver.SaveReplay(ctx, s.Run, id, "old", live); err != nil {
		return err
	}
	req := store.Request{ID: id, Session: ex.Session, Seq: ex.Seq, Method: ex.Method, URL: ex.URL,
		Headers: ex.Headers, Body: ex.Body, Status: ex.Status, RespHeaders: ex.RespHeaders,
		RespBody: ex.RespBody}
	for _, t := range s.Targets {
		sess := s.sessions[t.Name+"\x00"+ex.Session]
		if sess == nil {
			sess = replayer.NewSession()
			s.sessions[t.Name+"\x00"+ex.Session] = sess
		}
		if err := s.rp.Saver.SaveReplay(ctx, s.Run, id, t.Name, s.rp.Step(ctx, t.URL, sess, req)); err != nil {
			return err
		}
	}
	return nil
}

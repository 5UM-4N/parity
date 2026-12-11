package recorder

import (
	"context"
	"log"
	"sync"
	"sync/atomic"

	"github.com/ThiruvarankanM/parity/engine/internal/store"
)

// StoreSink writes exchanges off the request path so the proxy adds no DB latency.
type StoreSink struct {
	st        *store.Store
	recording int64
	ch        chan store.Exchange
	wg        sync.WaitGroup
	saved     atomic.Int64
	failed    atomic.Int64
	// Shadow, if set, mirrors each saved exchange; it runs here, off the request path.
	Shadow *Shadow
}

func NewStoreSink(st *store.Store, recording int64, buffer int) *StoreSink {
	s := &StoreSink{st: st, recording: recording, ch: make(chan store.Exchange, buffer)}
	s.wg.Add(1)
	go s.loop()
	return s
}

func (s *StoreSink) Save(ex store.Exchange) { s.ch <- ex }

func (s *StoreSink) loop() {
	defer s.wg.Done()
	for ex := range s.ch {
		id, err := s.st.SaveExchange(context.Background(), s.recording, ex)
		if err != nil {
			s.failed.Add(1)
			log.Printf("save %s#%d: %v", ex.Session, ex.Seq, err)
			continue
		}
		s.saved.Add(1)
		if s.Shadow != nil {
			if err := s.Shadow.mirror(context.Background(), id, ex); err != nil {
				log.Printf("shadow %s#%d: %v", ex.Session, ex.Seq, err)
			}
		}
	}
}

// Close drains pending writes.
func (s *StoreSink) Close() (saved, failed int64) {
	close(s.ch)
	s.wg.Wait()
	return s.saved.Load(), s.failed.Load()
}

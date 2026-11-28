// The server harness mirrors umputun/ralphex's pkg/web at the parent commit
// abaf2af7 (pre-fix): each session owns one go-sse Server with the Joe
// provider and a FiniteReplayer history (ralphex pkg/web/session.go:177-208,
// NewSession builds exactly this), so the fan-out observed below runs on the
// library code production uses (github.com/tmaxmax/go-sse v0.12.0, the same
// version pinned in ralphex's go.mod at abaf2af7).
package main

import (
	"context"
	"net"
	"net/http"
	"time"

	"github.com/tmaxmax/go-sse"
)

// topic mirrors ralphex's defaultTopic (pkg/web/session.go).
const topic = "events"

// replayerSize mirrors ralphex's DefaultReplayerSize (10000 events).
const replayerSize = 10000

// damServer is one session shaped like ralphex's Session.SSE: a go-sse Server
// with the Joe provider and a FiniteReplayer history.
type damServer struct {
	addr string
	sse  *sse.Server
	srv  *http.Server
}

func newDamServer() (*damServer, error) {
	replayer, err := sse.NewFiniteReplayer(replayerSize, true)
	if err != nil {
		return nil, err
	}
	return &damServer{
		sse: &sse.Server{
			Provider: &sse.Joe{Replayer: replayer},
			OnSession: func(_ http.ResponseWriter, _ *http.Request) ([]string, bool) {
				return []string{topic}, true
			},
		},
	}, nil
}

// start listens on 127.0.0.1:0. The /events handler is ralphex's handleEvents
// at abaf2af7 (session.SSE.ServeHTTP) with the wrap call inserted: the
// identity for PLAIN, the #487 wrapper for AFTER, the counterfactual wrapper
// for ONESHOT.
func (d *damServer) start(wrap func(http.ResponseWriter) http.ResponseWriter) error {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return err
	}
	d.addr = ln.Addr().String()
	mux := http.NewServeMux()
	mux.HandleFunc("/events", func(w http.ResponseWriter, r *http.Request) {
		d.sse.ServeHTTP(wrap(w), r)
	})
	d.srv = &http.Server{Handler: mux}
	go d.srv.Serve(ln)
	return nil
}

// publish mirrors ralphex's Session.Publish (session.go:623): one message to
// the session's topic, called from the caller's own goroutine — in production
// that goroutine is the run itself (BroadcastLogger feeds it every progress line).
func (d *damServer) publish() error {
	msg := &sse.Message{}
	msg.AppendData(payload)
	return d.sse.Publish(msg, topic)
}

// publishBounded runs one publish in the background and fails the demo if it
// does not return within timeout — a publish that never returns is exactly
// the freeze this article documents, and the demo must not follow it into the
// hang.
func (d *damServer) publishBounded(i int, timeout time.Duration) error {
	done := make(chan error, 1)
	go func() { done <- d.publish() }()
	select {
	case err := <-done:
		return err
	case <-time.After(timeout):
		fail("publish #%d did not return within %v", i, timeout)
		return nil
	}
}

func (d *damServer) stop() {
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	_ = d.srv.Shutdown(ctx)
}

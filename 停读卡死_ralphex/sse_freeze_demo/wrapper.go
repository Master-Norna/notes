package main

import (
	"fmt"
	"net/http"
	"time"
)

// sseClientWriter and sseWriter are extracted verbatim from umputun/ralphex
// at merge commit 76607e06 (PR #487), pkg/web/server.go lines 285-353; the
// only change is that the Server field s.sseWriteTimeout becomes a timeout
// parameter. The production constant, for the record (same file):
//
//	const defaultSSEWriteTimeout = 10 * time.Second
//
// The demo runs the phases with demoTimeout (1s) so a stalled subscriber is
// dropped quickly; the refresh behavior is scale-independent.
const defaultSSEWriteTimeout = 10 * time.Second

// sseClientWriter sets a write deadline before every write and flush so a
// slow SSE subscriber cannot block the publisher.
type sseClientWriter struct {
	http.ResponseWriter
	rc      *http.ResponseController
	timeout time.Duration
}

// Write sets the deadline, then writes through to the underlying writer.
func (w *sseClientWriter) Write(p []byte) (int, error) {
	_ = w.rc.SetWriteDeadline(time.Now().Add(w.timeout))
	n, err := w.ResponseWriter.Write(p)
	if err != nil {
		return n, fmt.Errorf("write sse event: %w", err)
	}
	return n, nil
}

// Flush sets the deadline, then flushes the underlying writer if it supports
// it.
func (w *sseClientWriter) Flush() {
	_ = w.FlushError()
}

// FlushError sets the deadline and reports a flush error, so go-sse keeps
// seeing the underlying writer's FlushError instead of only http.Flusher.
func (w *sseClientWriter) FlushError() error {
	_ = w.rc.SetWriteDeadline(time.Now().Add(w.timeout))
	if f, ok := w.ResponseWriter.(interface{ FlushError() error }); ok {
		if err := f.FlushError(); err != nil {
			return fmt.Errorf("flush sse event: %w", err)
		}
		return nil
	}
	if f, ok := w.ResponseWriter.(http.Flusher); ok {
		f.Flush()
	}
	return nil
}

// sseWriter bounds SSE writes when w supports flushing. A writer that
// supports neither http.Flusher nor FlushError is passed through untouched,
// so go-sse rejects it with the same "unsupported" error as before.
func sseWriter(w http.ResponseWriter, timeout time.Duration) http.ResponseWriter {
	_, flusher := w.(http.Flusher)
	_, flusherError := w.(interface{ FlushError() error })
	if !flusher && !flusherError {
		return w
	}
	if timeout <= 0 {
		timeout = defaultSSEWriteTimeout
	}
	return &sseClientWriter{
		ResponseWriter: w,
		rc:             http.NewResponseController(w),
		timeout:        timeout,
	}
}

// oneshotWriter is the counterfactual wrapper used by the ONESHOT phase.
// Like sseClientWriter it exposes Flush/FlushError and bounds writes with a
// deadline, but the deadline is fixed when the stream opens and is never
// refreshed. Consequences, both observable in the demo:
//   - a stalled client is still dropped — by the time its buffered write
//     actually blocks, the fixed deadline has long since passed, so the write
//     fails at once;
//   - a healthy client that simply idles longer than the deadline between
//     events is dropped too, because its write inherits the expired deadline
//     instead of getting a fresh one.
//
// The merged test TestServer_HandleEvents_ActiveClientStaysConnected exists
// to catch exactly this second failure: the deadline must be refreshed on
// every write.
type oneshotWriter struct {
	http.ResponseWriter
	rc       *http.ResponseController
	deadline time.Time
}

func newOneshotWriter(w http.ResponseWriter, timeout time.Duration) http.ResponseWriter {
	return &oneshotWriter{
		ResponseWriter: w,
		rc:             http.NewResponseController(w),
		deadline:       time.Now().Add(timeout),
	}
}

func (w *oneshotWriter) Write(p []byte) (int, error) {
	_ = w.rc.SetWriteDeadline(w.deadline) // the same stale moment every time
	n, err := w.ResponseWriter.Write(p)
	if err != nil {
		return n, err
	}
	return n, nil
}

func (w *oneshotWriter) Flush() {
	_ = w.FlushError()
}

// FlushError never touches the deadline: that is the bug under test.
func (w *oneshotWriter) FlushError() error {
	if f, ok := w.ResponseWriter.(interface{ FlushError() error }); ok {
		return f.FlushError()
	}
	if f, ok := w.ResponseWriter.(http.Flusher); ok {
		f.Flush()
	}
	return nil
}

package main

import (
	"errors"
	"fmt"
	"net"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

// stalledClient opens a real TCP connection to the /events endpoint, shrinks
// its receive buffer to 4 KiB and sends the SSE request, then leaves it
// unread — the "closed laptop lid / frozen tab" client from the PR. The
// connection is deliberately never read from: any reads (even into a discard)
// would reopen the TCP window and let the writes keep flowing. Detecting the
// server's side of a drop is done instead with stallClosed, and only after
// the phase's critical window has ended.
func stalledClient(addr string) *net.TCPConn {
	c, err := net.Dial("tcp", addr)
	if err != nil {
		fatalf("stalled dial: %v", err)
	}
	tc := c.(*net.TCPConn)
	_ = tc.SetReadBuffer(4096)
	if _, err := fmt.Fprintf(tc, "GET /events HTTP/1.1\r\nHost: %s\r\nAccept: text/event-stream\r\n\r\n", addr); err != nil {
		fatalf("stalled request: %v", err)
	}
	return tc
}

// stallClosed checks whether the server side of a stalled connection has been
// closed. It must only be called after the phase's critical window: at that
// point, if the server dropped the subscriber, the client socket is already
// at CLOSE_WAIT, so the first read returns io.EOF at once and consumes no
// live window. Returns false when a timeout fires instead (the connection is
// still open — which, before the fix, is the normal state: there is nothing
// that ever closes it).
func stallClosed(tc *net.TCPConn, wait time.Duration) bool {
	_ = tc.SetReadDeadline(time.Now().Add(wait))
	buf := make([]byte, 4096)
	for {
		_, err := tc.Read(buf)
		if err == nil {
			continue // drain bytes the server already flushed; wait for the FIN
		}
		var netErr net.Error
		if errors.As(err, &netErr) && netErr.Timeout() {
			return false // deadline expired, nothing arrived: still open
		}
		return true // io.EOF (the FIN) or a reset: the server closed it
	}
}

// activeClient connects like a browser EventSource and keeps reading the
// stream the whole time, counting the "id: N" lines as they arrive.
type activeClient struct {
	count  atomic.Int64 // events received so far
	latest atomic.Int64 // last event ID seen
	lost   chan struct{}
	conn   *net.TCPConn
}

func newActiveClient(addr string) *activeClient {
	c, err := net.Dial("tcp", addr)
	if err != nil {
		fatalf("active dial: %v", err)
	}
	tc := c.(*net.TCPConn)
	if _, err := fmt.Fprintf(tc, "GET /events HTTP/1.1\r\nHost: %s\r\nAccept: text/event-stream\r\n\r\n", addr); err != nil {
		fatalf("active request: %v", err)
	}
	a := &activeClient{lost: make(chan struct{}), conn: tc}
	var once sync.Once
	go func() {
		var pending []byte
		buf := make([]byte, 16384)
		for {
			n, err := tc.Read(buf)
			if n > 0 {
				pending = append(pending, buf[:n]...)
				for {
					i := lineEnd(pending)
					if i < 0 {
						break
					}
					line := strings.TrimSpace(string(pending[:i]))
					pending = pending[i+1:]
					if id, ok := parseID(line); ok {
						a.count.Add(1)
						a.latest.Store(id)
					}
				}
			}
			if err != nil {
				once.Do(func() { close(a.lost) })
				return
			}
		}
	}()
	return a
}

// waitCount blocks until the client has received at least want events or the
// timeout elapses (or the connection was lost).
func (a *activeClient) waitCount(want int64, timeout time.Duration) bool {
	deadline := time.Now().Add(timeout)
	for a.count.Load() < want {
		select {
		case <-a.lost:
			return false
		case <-time.After(20 * time.Millisecond):
			if time.Now().After(deadline) {
				return false
			}
		}
	}
	return true
}

// lineEnd finds the end of the first line in b (the demo stream is
// \n-delimited text/event-stream).
func lineEnd(b []byte) int {
	for i := 0; i < len(b); i++ {
		if b[i] == '\n' {
			return i
		}
	}
	return -1
}

func parseID(line string) (int64, bool) {
	const prefix = "id: "
	if !strings.HasPrefix(line, prefix) {
		return 0, false
	}
	id, err := strconv.ParseInt(strings.TrimSpace(line[len(prefix):]), 10, 64)
	if err != nil {
		return 0, false
	}
	return id, true
}

// replayClient reconnects with a Last-Event-Id header, like the browser's
// EventSource does after a drop, and reads for up to maxRead, returning how
// many "id" lines it saw (the replay from the FiniteReplayer window) and the
// first ID among them.
func replayClient(addr string, lastEventID int64, maxRead time.Duration) (n int, firstID int64) {
	c, err := net.Dial("tcp", addr)
	if err != nil {
		fatalf("replay dial: %v", err)
	}
	defer c.Close()
	tc := c.(*net.TCPConn)
	if _, err := fmt.Fprintf(tc, "GET /events HTTP/1.1\r\nHost: %s\r\nAccept: text/event-stream\r\nLast-Event-Id: %d\r\n\r\n", addr, lastEventID); err != nil {
		fatalf("replay request: %v", err)
	}
	_ = tc.SetReadDeadline(time.Now().Add(maxRead))
	var pending []byte
	buf := make([]byte, 16384)
	for {
		nr, err := tc.Read(buf)
		if nr > 0 {
			pending = append(pending, buf[:nr]...)
			for {
				i := lineEnd(pending)
				if i < 0 {
					break
				}
				line := strings.TrimSpace(string(pending[:i]))
				pending = pending[i+1:]
				if id, ok := parseID(line); ok {
					n++
					if firstID == 0 {
						firstID = id
					}
				}
			}
		}
		if err != nil {
			return n, firstID
		}
	}
}

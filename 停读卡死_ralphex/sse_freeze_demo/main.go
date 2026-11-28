// Command sse_freeze_demo reproduces the stalled-subscriber freeze fixed by
// umputun/ralphex PR #487 (merge 76607e06, parent abaf2af7) and shows why the
// write deadline must be refreshed.
//
// All four phases use the PR's real-socket recipe: a raw TCP client with a
// 4 KiB receive buffer that sends the SSE request and never reads (a closed
// laptop lid, a frozen tab), and 32 KiB events published from the caller's
// own goroutine — the way ralphex's BroadcastLogger publishes progress lines.
//
//	PLAIN    parent-commit behavior: one stalled client blocks Publish forever
//	ONESHOT  counterfactual: the deadline is set once and never refreshed —
//	         a healthy client that idles past it is dropped too
//	AFTER    merged fix: the deadline is refreshed on every write — only the
//	         truly stalled subscriber is dropped, active clients stay
//	REPLAY   reuses the AFTER server: reconnecting with Last-Event-Id fills
//	         the gap from the 10000-event FiniteReplayer window
//
// The demo per-write deadline is 1 s so drops happen quickly; production
// uses defaultSSEWriteTimeout = 10 s (pkg/web/server.go at 76607e06).
//
// Run: go run .
package main

import (
	"fmt"
	"net/http"
	"os"
	"runtime"
	"strings"
	"time"
)

const (
	payloadSize = 32 * 1024
	blockGuard  = 3 * time.Second         // the PR test's guard: a publish blocked over 3 s
	demoTimeout = 1 * time.Second         // per-write deadline in the demo; production: 10 s
	idleGap     = 2500 * time.Millisecond // longer than 2x demoTimeout (the PR test uses 2x)
)

var (
	payload  = strings.Repeat("x", payloadSize)
	failures = []string{}
)

func main() {
	fmt.Println("sse_freeze_demo — umputun/ralphex PR #487 (merge 76607e06, parent abaf2af7)")
	fmt.Println("recipe: 4 KiB receive buffer that never reads; 32 KiB events published from the caller's goroutine")
	fmt.Printf("demo per-write deadline %s (production: %s)\n", demoTimeout, defaultSSEWriteTimeout)

	plainPhase()
	oneshotPhase()
	afterPhase()
	report()
}

// plainPhase: parent-commit behavior. handleEvents did session.SSE.ServeHTTP(w,
// r) unwrapped; with a stalled client the fan-out blocks and every publish
// after it queues behind it.
func plainPhase() {
	fmt.Println()
	fmt.Println("PLAIN — parent-commit behavior, wrap = identity")
	d := mustServer()
	defer d.stop()
	if err := d.start(func(w http.ResponseWriter) http.ResponseWriter { return w }); err != nil {
		fatalf("plain start: %v", err)
	}
	stall := stalledClient(d.addr)
	time.Sleep(150 * time.Millisecond) // let the server register the client

	stalledAt := 0
	started := time.Now()
	for i := 1; i <= 500 && stalledAt == 0; i++ {
		// each publish runs in the background: before the fix a blocked
		// publish never returns, and the demo must not follow it into the
		// freeze
		begin := time.Now()
		done := make(chan error, 1)
		go func() { done <- d.publish() }()
		select {
		case err := <-done:
			if err != nil {
				fatalf("plain publish %d: %v", i, err)
			}
		case <-time.After(blockGuard - time.Since(begin)):
			stalledAt = i
			// the blocked publish IS the freeze; one more in the background
			// must not return within 1.5 s either
			done2 := make(chan error, 1)
			go func() { done2 <- d.publish() }()
			select {
			case err := <-done2:
				fail("plain: the follow-up publish returned after the stall (%v), freeze not sustained", err)
			case <-time.After(1500 * time.Millisecond):
			}
		}
	}
	if stalledAt == 0 {
		fail("plain: no publish blocked past the 3 s guard within 500 events")
		return
	}
	block := dumpJoeStart()
	if !strings.Contains(block, "net.(*conn).Write") ||
		(!strings.Contains(block, "(*Session).Send") && !strings.Contains(block, "(*Session).Flush")) {
		fail("plain: expected the fan-out goroutine blocked in Send/Flush / net.(*conn).Write, got:\n%s", block)
	}
	fmt.Printf("  publishes 1..%d: under the guard (kernel buffers absorb)\n", stalledAt-1)
	fmt.Printf("  publish #%d stays blocked past the 3 s guard; a follow-up publish is still blocked after +1.5 s\n", stalledAt)
	fmt.Printf("  (the PR's Linux repro blocks at event #4 with this recipe; here the kernel absorbs one more event — #5 — %v since start)\n", time.Since(started).Round(time.Millisecond))
	fmt.Println("  the fan-out goroutine, blocked exactly where the PR's repro put it:")
	for _, line := range strings.Split(block, "\n") {
		if strings.TrimSpace(line) != "" {
			fmt.Println("    " + line)
		}
	}
	// before #487 nothing ever terminates the stalled connection: a short
	// probe read must time out instead of seeing the FIN
	if stallClosed(stall, 300*time.Millisecond) {
		fail("plain: the server closed the stalled connection, but before #487 nothing ever does")
	} else {
		fmt.Println("  the stalled connection is still open: before the fix nothing ever terminates it")
	}
}

// oneshotPhase: counterfactual wrapper, deadline fixed at open and never
// refreshed. The stalled client is dropped, but the healthy one is dropped
// with it as soon as it idles longer than the deadline.
func oneshotPhase() {
	fmt.Println()
	fmt.Println("ONESHOT — counterfactual, deadline fixed at open, never refreshed")
	d := mustServer()
	defer d.stop()
	wrap := func(w http.ResponseWriter) http.ResponseWriter { return newOneshotWriter(w, demoTimeout) }
	if err := d.start(wrap); err != nil {
		fatalf("oneshot start: %v", err)
	}
	active := newActiveClient(d.addr)
	stall := stalledClient(d.addr)
	time.Sleep(150 * time.Millisecond)

	if err := d.publishBounded(1, 5*time.Second); err != nil {
		fatalf("oneshot publish 1: %v", err)
	}
	if !active.waitCount(1, time.Second) {
		fail("oneshot: the active client did not receive event 1")
	}
	time.Sleep(idleGap) // 2.5 s: the fixed deadline (1 s) is long past
	if err := d.publishBounded(2, 5*time.Second); err != nil {
		fatalf("oneshot publish 2: %v", err)
	}
	select {
	case <-active.lost:
		fmt.Printf("  event 1 went through; after a %v idle, the next write inherits the expired deadline\n", idleGap)
		fmt.Printf("  the healthy client is dropped with it (it has only received %d events)\n", active.count.Load())
	case <-time.After(500 * time.Millisecond):
		fail("oneshot: the healthy client was not dropped by the expired deadline")
	}
	// the stalled client went down in the same fan-out: its socket is at
	// CLOSE_WAIT by now, so the probe read is an immediate EOF
	if !stallClosed(stall, 2*time.Second) {
		fail("oneshot: the stalled client was not dropped")
	}
}

// afterPhase: the merged fix (per-write deadline, refreshed on every write),
// followed by the REPLAY phase on the same server.
func afterPhase() {
	fmt.Println()
	fmt.Println("AFTER — merged fix, deadline refreshed on every write")
	d := mustServer()
	defer d.stop()
	wrap := func(w http.ResponseWriter) http.ResponseWriter { return sseWriter(w, demoTimeout) }
	if err := d.start(wrap); err != nil {
		fatalf("after start: %v", err)
	}
	active := newActiveClient(d.addr)
	stall := stalledClient(d.addr)
	time.Sleep(150 * time.Millisecond)

	// pump 32 KiB events until the stalled subscriber's buffered write hits
	// the deadline: that single publish takes ~demoTimeout, and the very next
	// one must be fast again (the subscription is gone by then)
	slowAt, slowDur, total := 0, time.Duration(0), 0
pump:
	for i := 1; i <= 300; i++ {
		t0 := time.Now()
		done := make(chan error, 1)
		go func() { done <- d.publish() }()
		select {
		case err := <-done:
			if err != nil {
				fatalf("after publish %d: %v", i, err)
			}
		case <-time.After(5 * time.Second):
			fail("after: publish %d did not return within 5 s (the deadline is 1 s)", i)
			break pump
		}
		dt := time.Since(t0)
		total = i
		if dt > 500*time.Millisecond {
			slowAt, slowDur = i, dt
		}
		if slowAt != 0 {
			t1 := time.Now()
			if err := d.publishBounded(i+1, 5*time.Second); err != nil {
				fatalf("after confirm publish: %v", err)
			}
			total++
			if dt := time.Since(t1); dt > 200*time.Millisecond {
				fail("after: the publish right after the drop still took %v", dt)
			}
			break
		}
	}
	if slowAt == 0 {
		fail("after: no publish waited on the write deadline (the stall never engaged?)")
	} else {
		fmt.Printf("  the stalled subscriber's buffered write hit the deadline on publish #%d (that publish waited %v ≈ the deadline)\n", slowAt, slowDur.Round(time.Millisecond))
		fmt.Println("  ...and only its own subscription is what Joe dropped; the next publish is fast again")
	}

	// after the drop, publishing must stay fast
	burstStart := time.Now()
	for i := 0; i < 10; i++ {
		if err := d.publishBounded(100+i, 5*time.Second); err != nil {
			fatalf("after burst publish %d: %v", i, err)
		}
	}
	if burst := time.Since(burstStart); burst > 500*time.Millisecond {
		fail("after: 10 publishes took %v, expected well under 500 ms", burst)
	} else {
		fmt.Printf("  after the drop, 10 x 32 KiB publishes in %v\n", burst.Round(time.Millisecond))
	}

	// the active client must survive an idle gap longer than the deadline:
	// the write that ends the gap carries a fresh deadline
	before := active.count.Load()
	if err := d.publishBounded(201, 5*time.Second); err != nil {
		fatalf("after idle-probe publish 1: %v", err)
	}
	time.Sleep(idleGap)
	if err := d.publishBounded(202, 5*time.Second); err != nil {
		fatalf("after idle-probe publish 2: %v", err)
	}
	if !active.waitCount(before+2, time.Second) {
		fail("after: the active client was dropped after a %v idle (received %d, wanted %d)", idleGap, active.count.Load(), before+2)
	} else {
		fmt.Printf("  the active client survived a %v idle between events — the deadline is refreshed on the write that ends the gap\n", idleGap)
	}
	// the stalled client's connection really is the one the server terminated
	if !stallClosed(stall, 2*time.Second) {
		fail("after: the stalled client's connection was not closed by the server")
	}

	// REPLAY: reconnect with Last-Event-Id: 1, like the browser's EventSource
	// does after the drop; the FiniteReplayer window (10000 events) fills the
	// gap. go-sse assigns auto IDs from 0, so the k events carry ids 0..k-1,
	// and "Last-Event-Id: 1" replays from the event after id 1, i.e. 2..k-1
	fmt.Println()
	fmt.Println("REPLAY — same server, reconnect with Last-Event-Id: 1")
	replayed, firstID := replayClient(d.addr, 1, 3*time.Second)
	k := total + 12 // events published so far: pump (incl. confirm) + burst 10 + probe 2
	fmt.Printf("  %d events published so far (ids 0..%d); the window holds the last %d\n", k, k-1, replayerSize)
	fmt.Printf("  the window replayed %d event(s) starting at id %d (expected %d, first id 2)\n", replayed, firstID, k-2)
	if firstID != 2 {
		fail("replay: first replayed id is %d, expected 2", firstID)
	}
	if replayed < k-2 {
		fail("replay: only %d of %d windowed events came back in 3 s", replayed, k-2)
	}
}

func mustServer() *damServer {
	d, err := newDamServer()
	if err != nil {
		fatalf("newDamServer: %v", err)
	}
	return d
}

// dumpJoeStart returns the stack of the go-sse fan-out goroutine (Joe.start),
// trimmed to keep the report compact.
func dumpJoeStart() string {
	buf := make([]byte, 1<<20)
	n := runtime.Stack(buf, true)
	text := string(buf[:n])
	idx := strings.Index(text, "go-sse.(*Joe).start")
	if idx < 0 {
		return "<no go-sse.(*Joe).start goroutine in the dump>"
	}
	start := strings.LastIndex(text[:idx], "goroutine ")
	frame := idx - start // position of the frame inside the block
	block := text[start:]
	if end := strings.Index(block[frame:], "\n\ngoroutine"); end > 0 {
		block = block[:frame+end]
	}
	// keep the whole frame list: the outer frames (the sse Session.Send and
	// the Joe.start loop) sit at the bottom of the block
	lines := strings.Split(block, "\n")
	if len(lines) > 45 {
		lines = lines[:45]
	}
	return strings.Join(lines, "\n")
}

func report() {
	fmt.Println()
	if len(failures) == 0 {
		fmt.Println("ALL OK")
		return
	}
	for _, f := range failures {
		fmt.Fprintln(os.Stderr, "FAIL: "+f)
	}
	fmt.Fprintf(os.Stderr, "%d check(s) failed\n", len(failures))
	os.Exit(1)
}

func fail(format string, a ...any) {
	msg := fmt.Sprintf(format, a...)
	failures = append(failures, msg)
	fmt.Println("  FAIL: " + msg)
}

func fatalf(format string, a ...any) {
	fmt.Fprintf(os.Stderr, "fatal: "+format+"\n", a...)
	os.Exit(1)
}

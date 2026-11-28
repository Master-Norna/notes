# One stalled SSE client froze ralphex's whole run

ralphex is an open-source LLM coding-runner framework (it reads a markdown plan and lets a model loop over tasks); with `--serve` up, the run's main goroutine pushes progress to the browser over SSE in real time. The problem: any SSE client that stops reading — a lid-closed laptop, a frozen tab, a dead proxy — makes the next progress line freeze the **whole run**. It is in every current release: the web dashboard landed in PR [#17](https://github.com/umputun/ralphex/pull/17) (2026-01-25), it is in all 71 releases from v0.4.0 (2026-01-26) onward, no exceptions; the fix (PR [#487](https://github.com/umputun/ralphex/pull/487), merged 2026-11-26) has not shipped in any release yet. Until the next release carries it, the defenses number two: when a run suddenly stops printing progress while the machine itself is fine, first check whether the browser tab with the dashboard is dead; and before putting a machine to sleep, do not leave the dashboard tab half-frozen.

## Who is waiting on whom

Under `--serve`, the run's logger is wrapped in a `BroadcastLogger`: each progress line goes to the terminal first, then is pushed verbatim to that session's SSE service (broadcast_logger.go: 184-188). Each session has its own `sse.Server`, provider the go-sse library's `Joe` (session.go: 193-200).

Joe dispatches synchronously by default — the library's own comment says so (v0.12.0 joe.go: 86-88): "Events are also sent synchronously to subscribers, so a blocking subscriber blocks the others." Inside is a select loop: `Publish` drops the event into an unbuffered channel; the loop takes the event, writes it into the 10000-entry replay buffer, then `Send` + `Flush` to the subscribers one by one (joe.go: 242-261):

```go
for done, sub := range j.subscribers {
    if topicsIntersect(sub.Topics, msg.topics) {
        err := sub.Client.Send(msg.message)
        if err == nil {
            err = sub.Client.Flush()
        }
        if err != nil {
            done <- err
            j.removeSubscriber(done)
        }
    }
}
```

That `Send` runs all the way down to `ResponseWriter.Write` — one TCP write. One client stops reading, the write blocks, and the loop cannot get past that client; the next `Publish` can only line up behind it on the unbuffered channel.

## The stalled end: it does not time out

A client disconnecting in the usual ways has three postures: an active close (RST/FIN, the write errors immediately), a read timeout, or the keep-alive expiry with the kernel sending an RST. A lid-closed laptop fits none of the three: the TCP connection is alive, the receive window is zero, **neither side reports an error**, and the write just hangs there.

The repro needs only a bare socket: `SetReadBuffer(4096)`, send one `GET /events`, then never read a byte; the server fires 32 KiB events. The goroutine stack recorded at freeze time (local Windows, two inlined frames and internal frames elided):

```
go-sse.(*Joe).start                  joe.go:246
go-sse.(*Session).Flush              session.go:53
net/http.(*response).FlushError      server.go:1765
net/http.(*chunkWriter).flush        server.go:406
bufio.(*Writer).Flush                bufio.go:642
net.(*conn).Write                    net.go:208
internal/poll.(*FD).waitIO           [IO wait, never returns]
```

The PR's Linux machine locked up on the fourth 32 KiB event (no return in 3 seconds); my local kernel absorbed one more, so it came on the fifth. Once the first `Publish` is stuck, every later progress line waits behind it — the PR's words: the whole run stalls behind that client.

## What gets dragged in

First the run itself: the synchronous call goes out of the run's main goroutine (the PR's words: the run's main loop for progress logging), and while it is stuck, the run is parked in that logging call.

Next the dashboard's 5-second heartbeat. `watcher.go` drives `RefreshStates` with a 5-second ticker (watcher.go: 239-247), which walks the sessions querying state; a session that just ended must go through `StopTailing`, and `StopTailing` waits on `feedDone` (session.go: 552), which waits until the `feedEvents` responsible for that session's progress file has finished before closing — and `feedEvents` walks the same `Publish`, line by line (session.go: 652). If that session has a stalled client, `feedDone` never closes, `RefreshStates` sits in the loop, and the next active → completed switch of every session hangs with it.

One less visible: `handleEvents` waits for the connection to be removed before returning; a session with a stalled client walks all the way to the shutdown timeout, and its 5-second `Shutdown` span (server.go: 127) is spent on that connection too.

## It handled this, then regressed

This kind of trouble is not unhandled in ralphex's own code. The dashboard landed in PR [#17](https://github.com/umputun/ralphex/pull/17) (2026-01-25): that version first wrote a custom Hub/Buffer (about 220 lines between the two), commented "log and track dropped SSE events for slow clients", and the `Hub.DroppedEvents` counter even had a dedicated coverage test (0% → 100%). The same PR then refactored it into "replace the custom SSE implementation with go-sse library" — the Hub became a per-session `sse.Server`, and history replay went to `FiniteReplayer`. The two capabilities traded away were non-blocking send and slow-client eviction — exactly the whole ingredient of this bug.

Fix #487 puts "eviction" back; it only moves the eviction point from the application layer onto the write's deadline.

## A new deadline on every write

The change is in `handleEvents`: the `ResponseWriter` is wrapped before it is handed to go-sse (merge tree server.go: 376). The wrapper is a struct factory whose two core methods set a 10-second deadline via `http.ResponseController` before every write and every flush:

```go
func (w *sseClientWriter) Write(p []byte) (int, error) {
    _ = w.rc.SetWriteDeadline(time.Now().Add(w.timeout))
    n, err := w.ResponseWriter.Write(p)
    if err != nil {
        return n, fmt.Errorf("write sse event: %w", err)
    }
    return n, nil
}
```

The key detail is `time.Now()`: **the deadline is refreshed before every write**. A client that keeps reading never reaches the deadline — read back after 30 seconds of silence and its write carries a fresh 10 seconds. I built the counterfactual: the deadline set once, never refreshed — the stalled client is still evicted, but a healthy client silent for more than 2.5 times the deadline is killed by mistake too. The `TestServer_HandleEvents_ActiveClientStaysConnected` in the merge tree is aimed exactly at that style of writing: the silence between events is deliberately left longer than the deadline, and a disconnect fails the test.

The stalled client has no such luck: the write that cannot get out waits the full 10 seconds, `i/o timeout`, `Send` errors, and the `if err != nil` branch in the loop above runs — `removeSubscriber` pulls just that one, and publishing continues. The knock-on effect is written in the const comment of the merge tree (server.go: 285-294): dispatch is serial, so k stalled clients delay one publish by at most k × 10 seconds and are then all evicted; 10 seconds is "far more than a normal (few-KiB) event needs".

Two details it is easy to trip on. The wrapper keeps `FlushError()`: go-sse's `getResponseWriter` recognizes it preferentially, and masking it cuts off the path that carries a flush failure into the eviction route; a writer that supports only the old `http.Flusher` is automatically wrapped in forwarding, so compatibility does not retreat. A `ResponseWriter` that supports neither flush form is passed through as-is, and go-sse still rejects it with 500 (`Server-sent events unsupported`), keeping the original behavior. `SetWriteDeadline` is soft for writers that do not support it (such as `httptest.ResponseRecorder`), the old behavior holds, and the existing tests pass without a line changed. At the transport level the boundary is pinned: what `pkg/web` serves is plain HTTP/1.1, and HTTP/2 is out of scope for this change (the PR's words). The whole change is `server.go` +87/-12 — the reduction is the field-column alignment of two constructors and the one-line argument swap in `ServeHTTP`; the tests add 215 lines.

## The dropped client comes back on its own

The browser's `EventSource` reconnects automatically after a disconnect (the dashboard's app.js backs off from 1 second to a 30-second cap). The new connection carries a `Last-Event-Id` header; go-sse's `Upgrade` reads it into the subscription, and when `Joe` admits it, replay comes first: `FiniteReplayer` (the window ralphex configures is `DefaultReplayerSize` = 10000) feeds the new client, one by one, the events after that ID. The REPLAY phase of the repro program: 18 events already sent (auto-numbered 0-17); the new connection reports `Last-Event-Id: 1`, and 16 are replayed starting from id 2, the first one being id 2.

The window is finite: stall for longer than 10000 events' worth of time, and the covered-over old half cannot be replayed. That is a boundary of the replay window itself (a new client would in any case only get the most recent 10000), not a regression brought in by eviction.

The repro program's four phases — freeze, counterfactual kill, continuation after eviction, replay makeup — all pass in `停读卡死_ralphex/sse_freeze_demo/` (`go run .`, about 20 seconds): in the PLAIN phase the fifth event's `Publish` does not return and the stack stops at `Joe.start`; in the AFTER phase the stalled client is dropped within 1 second, after which 10 × 32 KiB go out in 2 ms. Upstream has locked each phase's guard into a test too: `TestServer_HandleEvents_SlowClientDoesNotBlockPublish` uses the same recipe — open a real socket, never read, fire 32 KiB events until `handleEvents` returns; on the parent tree the stuck `Publish` trips the 3-second guard, and after the change the stalled client is pulled at the write deadline while later publishes stay fast.

Next time I sit downstream of a synchronous broadcast, the first thing I ask: what happens if one client stops reading; for a library whose answer is "wait", I have to draw the eviction boundary myself.

Upstream: `umputun/ralphex`, [#487](https://github.com/umputun/ralphex/pull/487), parent commit [abaf2af7](https://github.com/umputun/ralphex/commit/abaf2af797acceee1a05514fbfc9b2101672a6be), merge commit [76607e06](https://github.com/umputun/ralphex/commit/76607e06d619a45090df7600e8455e149f0aae1d).

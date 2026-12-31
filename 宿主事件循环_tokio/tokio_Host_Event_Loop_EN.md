# tokio's host event loop: once the host takes the edge, `tick` must not skip the driver

When you drive tokio's `EventLoop` yourself, `next_sleep()` returning `Some(ZERO)` is not just a hint that there is still work. On the head under review, `250002e8`, an edge-triggered host can take the reactor's edge first, and then `tick` skips the driver because of `driver_fresh`; an already-ready task may never see another edge. [#8479](https://github.com/tokio-rs/tokio/pull/8479) merged on 2026-12-19; the author did not keep patching the two fixes offered on 12-09, but deleted the flag and moved `auto_advance` into `batch()`.

## Two counterexamples

Start with the edge. `tick(0)` only turns the driver and runs no tasks; `Core::tick` on `250002e8` writes, after the turn:

```rust
let driver_fresh = mem::take(&mut self.driver_fresh);
let poll = max_tasks == 0 || !driver_fresh;
// ...
self.driver_fresh = max_tasks == 0 && self.has_ready_tasks();
```

If the driver turn leaves ready tasks behind, `driver_fresh` is true; the next `tick(max_tasks > 0)` sees it, `poll` is false, and the tasks run without turning the driver again.

The problem lies between the two ticks: following the `poll(2)` example in the docs, the host uses the return value of `next_sleep()` as the timeout and waits on `event_fd`. `next_sleep()` only checks whether there is work; it does not clear `driver_fresh`. And when it returns `Some(ZERO)`, the host's zero-timeout `poll` may still consume the reactor's edge — edge-triggered notifies once. With the edge taken by the host and the next tick skipping the driver, the ready I/O gets no second notification, and the task can stay in Pending. The example in the docs takes exactly this path; `probe_a_tick_zero_then_wait_while_zero` reproduces it as reported by membphis, and `probe_c_write_between_tick_zero_and_tick` puts the write between the two ticks.

The paused clock is the other path. Under `start_paused(true)`, the old head's auto-advance exists only on the park timeout path; `tick` goes through the zero-timeout `park_yield`, and `tick(0)` does not advance the clock either. With the host driving by tick, the next timer may never come due; switch to park and the same probe completes (`probe_e_paused_clock_tick_host` and `probe_f_paused_clock_park_host`). The two counterexamples come from membphis and rosalbito: the former gave the minimal edge-host case in a comment on 12-09, and rosalbito's [guybedford/tokio#4](https://github.com/guybedford/tokio/pull/4) had proposed a paused-clock fix on the old structure back on 10-26. The 12-09 reply put both on the same head `250002e8`, with patches and measurements.

The loop the docs give a host is: wait on `event_fd` (or the `on_work_available` queue), with `next_sleep()` as the timeout, then `tick` until `next_sleep()` is no longer `Some(ZERO)`. `next_sleep()` reporting ZERO does not forbid the host from calling `poll` once: a `poll` with timeout 0 can still take an edge that is already pending. So the fix is not "don't poll when ZERO"; it is to let the `tick` after `next_sleep()` still turn the driver.

![Two breaks on the old head 250002e8: (1) after tick(0) turns the driver it leaves a ready task and driver_fresh is true; the host's next_sleep() returns Some(ZERO), its zero-timeout poll takes the reactor's edge (an edge-triggered notification fires once), the next tick skips the driver because of driver_fresh, and the ready I/O gets no second edge; (2) with a paused clock tick goes through the zero-timeout park_yield and tick(0) does not advance the clock, so the next timer never comes due. After the merge (1f8d97c7) driver_fresh is gone and tick turns the driver every time; batch() is driver turn → auto_advance → run_batch, and waiting is handed back to Tokio with park_and_tick()](assets/fig1_event_loop_breaks.png)

## Which flag the old patches cleared

The [comment](https://github.com/tokio-rs/tokio/pull/8479#issuecomment-7541974730) on #8479 on 12-09 gave two patches, both based on `250002e8`, applicable alone or stacked.

The edge one (`e4f23379`) keeps the shortcut and only turns `driver_fresh` from `bool` into `AtomicBool` (`EventLoop` needs `Sync`), clearing it to false in `next_sleep()`. See the causation: `next_sleep()` is the moment the wait is handed to the host, so the host may poll and take the edge on the strength of it; after this call, the next tick must not skip the driver on the old flag. The park fast path does not go through `next_sleep()`, so the existing `tick_after_a_park_that_woke_tasks_runs_them_first` still holds; `next_sleep()`'s return value does not look at this flag, and repeated or cross-thread calls mean at most one extra poll, never one fewer.

The paused-clock one (`40805857`) adds `can_auto_advance`/`auto_advance` to the driver handle: when there is no work, tick advances the clock to the next timer before its own driver turn (`tick(0)` included), and `next_sleep()` reports ZERO while paused with a timer pending; `spawn_blocking` and a wake after the previous turn still hold it back.

The author did not keep patching them; he restructured how the turn is executed.

## The merged design: delete the flag instead of clearing it again

On 12-10 the author replied: `tick()` now turns the driver every time, the whole `driver_fresh` block is gone, and the optimization moves to a new public API, `park_and_tick()`; the paused clock is advanced by `auto_advance` after the driver turn and before `run_batch`.

At the review head `af6d2715`, `batch()` runs in this order:

```rust
let (core, out) = driver(context, core, turn);
let core = context.auto_advance(core, turn);
let (core, ran) = context.run_batch(core, max_tasks);
```

`auto_advance` returns early when `turn.unparked` or `self.has_pending_work(&core)` is true, otherwise it calls `time.auto_advance(&driver.clock)`: only when the clock is `Paused` does it take the next timeout and `advance`, then process the expired timers. `BlockingSchedule::new` calls `clock.inhibit_auto_advance()` (count +1) and release calls `allow_auto_advance()` plus `unpark`; while the count is not 0, `clock.state()` is `PausedInhibited`, so `next_sleep()` returns the real timeout as usual and tick does not push the clock forward either. That way a running `spawn_blocking` does not advance a paused clock; in the test `spawn_blocking_holds_a_paused_clock`, `next_sleep()` gets `Some(20ms)` back.

`tick` turns the driver every time now; there is no longer a flag that says "the last turn left tasks, skip the driver". When you want to hand waiting back to Tokio itself, use `park_and_tick()`: the park wait is the driver turn, and the task batch follows directly, without the extra driver turn that `park` then `tick` would cost.

The old patches `e4f23379`/`40805857` went unused because `driver_fresh` and the turn structure were replaced wholesale, not because of a merge conflict. `af6d2715` is the review head, not the merge commit; the merge commit is `1f8d97c7` (2026-12-19, parent `7f8f1b08`).

| scenario | `250002e8` | merged structure |
| --- | --- | --- |
| host waits on `event_fd` | `next_sleep()` does not clear `driver_fresh` | no such flag; `tick` turns the driver every time |
| Tokio waits | `park` + `tick` may turn the driver twice | `park_and_tick()` turns it once |
| paused clock + idle `tick` | does not advance | advances after the driver turn, held back by unpark/pending work |

## Review record

With the two old patches applied on 12-09, the new tests were red on `250002e8` and green with the patches: the edge case runs on Linux only, and the three paused-clock cases (callback host, descriptor host, `spawn_blocking` holding the advance) all passed; `rt_event_loop` Linux 52/52, Windows 32/32, lib 219/219; `time_pause`, `rt_time_start_paused` and `test_clock` unchanged, loom `current_thread::event_loop` 6/6. `cargo check -Dwarnings` passed on `rt`, `rt,test-util`, `full`, `full,test-util` (with and without `tokio_unstable`); rustfmt and clippy clean.

The 12-11 recheck of `af6d2715`: Linux `rt_event_loop` 51/51, Windows 31/31; the author had added `edge_taken_by_the_host_is_answered_by_a_tick`, `tick_zero_turns_the_driver_with_ready_work`, `paused_clock_advances_in_an_idle_tick` and `spawn_blocking_holds_a_paused_clock`; probes A–F all green (E is the paused-clock tick host completing in two ticks), stress G/H all green (32,000 spawns 39.7 ms, 200,000 host self-wake rounds 651 ms).

In the merge commit, `edge_taken_by_the_host_is_answered_by_a_tick` pins the edge path: `tick(0)` leaves one idle task behind so `next_sleep()` is ZERO, and the host does one zero-timeout `wait(Duration::ZERO)` first; after the peer writes a byte the host's `wait(10s)` gets the edge, and the following `drain()` runs both tasks, with `next_sleep()` back at None. `tick_zero_turns_the_driver_with_ready_work` watches the zero-task tick: under a paused clock a `yield_now` task is left in the queue and the clock is moved 1 ms by hand, and `tick(0)` still has to turn the driver and wake the expired timer.

## How to reproduce

The probes are Linux-only and correspond to `250002e8`. Copy `probe_evloop.rs` and `probe_evloop_wake.rs` from the article folder into the tokio working tree's `tokio/tests/`, then run with `full,test-util` and `tokio_unstable`:

```sh
export RUSTFLAGS='--cfg tokio_unstable'
cargo test -p tokio --features full,test-util --test probe_evloop -- --nocapture --test-threads=1
cargo test -p tokio --features full,test-util --test probe_evloop_wake -- --nocapture --test-threads=1
```

On the final version you can run the upstream `rt_event_loop` tests, notably `edge_taken_by_the_host_is_answered_by_a_tick`, `tick_zero_turns_the_driver_with_ready_work`, `paused_clock_advances_in_an_idle_tick` and `spawn_blocking_holds_a_paused_clock`:

```sh
export RUSTFLAGS='--cfg tokio_unstable'
cargo test -p tokio --features full,test-util --test rt_event_loop
```

Both sets of numbers come from real runs on 2026-12-09 (with the two old patches) and 12-11 (review of `af6d2715`).

**After the wait is handed to the host, the next `tick` must still be able to turn the driver; a paused clock cannot be expected to advance from the host's real waiting.**

Upstream: `tokio-rs/tokio`, [#8479](https://github.com/tokio-rs/tokio/pull/8479) (parent commit [`7f8f1b08f8804a3ebc0b237f8cbf1ecb6bb8db01`](https://github.com/tokio-rs/tokio/commit/7f8f1b08f8804a3ebc0b237f8cbf1ecb6bb8db01), merge commit [`1f8d97c74d7f0d86201b804ee7dc39a5a53cce2e`](https://github.com/tokio-rs/tokio/commit/1f8d97c74d7f0d86201b804ee7dc39a5a53cce2e), 2026-12-19).

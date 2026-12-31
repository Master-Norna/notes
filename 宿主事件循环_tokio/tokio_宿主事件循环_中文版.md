# tokio 的宿主事件循环：边沿被宿主拿走后，`tick` 不能再跳过 driver

自己驱动 tokio 的 `EventLoop` 时，`next_sleep()` 返回 `Some(ZERO)` 不只是“还有事”的提示。评审时的 head `250002e8` 上，边沿触发（edge-triggered）的宿主可以先拿走 reactor 的边沿，随后 `tick` 又因为 `driver_fresh` 跳过 driver，已就绪的任务可能一直等不到下一次边沿。[#8479](https://github.com/tokio-rs/tokio/pull/8479) 在 2026-12-19 合入；作者没有继续修补 12-09 给的两个补丁，而是删掉标志，把 `auto_advance` 放进 `batch()`。

## 两个反例

先看边沿那条。`tick(0)` 只轮 driver、不跑任务；`250002e8` 的 `Core::tick` 在 turn 之后写：

```rust
let driver_fresh = mem::take(&mut self.driver_fresh);
let poll = max_tasks == 0 || !driver_fresh;
// ...
self.driver_fresh = max_tasks == 0 && self.has_ready_tasks();
```

如果 driver turn 后留下了 ready 任务，`driver_fresh` 就是 true；下一次 `tick(max_tasks > 0)` 看到它，`poll` 为 false，直接跑任务，不再轮 driver。

问题在两次 tick 之间：宿主按文档里 `poll(2)` 的示例，用 `next_sleep()` 的返回值当超时等 `event_fd`。`next_sleep()` 只查有没有活，不清 `driver_fresh`；而它返回 `Some(ZERO)` 时，宿主那次零超时 `poll` 仍然可能消费掉 reactor 的边沿——边沿触发只通知一次。边沿被宿主拿走、下一 tick 又跳过 driver，已就绪的 I/O 就没有第二次通知，任务可能停在 Pending。文档里那个示例正好走这条路；探针 `probe_a_tick_zero_then_wait_while_zero` 按 membphis 的报告原样复现，`probe_c_write_between_tick_zero_and_tick` 把写入放在两次 tick 之间。

暂停时钟是另一条路。`start_paused(true)` 下，旧 head 的自动推进只在 park 的 timeout 路径；`tick` 走零超时的 `park_yield`，`tick(0)` 也不推进时钟。用 tick 驱动宿主时，下一步的计时器可以一直没到期；换成 park 驱动，同一份探针可以完成（`probe_e_paused_clock_tick_host` 与 `probe_f_paused_clock_park_host`）。两个反例分别来自 membphis 与 rosalbito：前者在 12-09 的评论里给了边沿宿主的最小情形，rosalbito 的 [guybedford/tokio#4](https://github.com/guybedford/tokio/pull/4) 在 10-26 就基于旧结构提过暂停时钟的修法。12-09 的回复把两条都落到同一个 head `250002e8` 上，带着补丁与实测。

文档给宿主的循环是：等待 `event_fd`（或 `on_work_available` 的队列），超时取 `next_sleep()`，然后 `tick` 到 `next_sleep` 不再是 `Some(ZERO)` 为止。`next_sleep()` 报 ZERO 并不禁止宿主先 `poll` 一次：超时取 0 的 `poll` 照样可能把已经挂起的边沿取走。所以修法不是让宿主「ZERO 时别 poll」，而是让 `next_sleep()` 之后的那次 `tick` 仍然去轮 driver。

![旧 head 250002e8 上的两条断点：① tick(0) 轮过 driver 后留下 ready 任务、driver_fresh 为真；宿主 next_sleep() 得 Some(ZERO) 后，零超时 poll 取走 reactor 的边沿（边沿触发只通知一次），下一次 tick 因 driver_fresh 跳过 driver，已就绪的 I/O 没有第二次边沿；② 暂停时钟下 tick 走零超时 park_yield、tick(0) 也不推进时钟，下一步计时器一直没到期。合并后（1f8d97c7）driver_fresh 删掉、tick 每次都转 driver，batch() 为 driver turn → auto_advance → run_batch，等待交回 Tokio 用 park_and_tick()](assets/fig1_event_loop_breaks.png)

## 旧补丁清的是哪一个标志

12-09 在 #8479 下的[评论](https://github.com/tokio-rs/tokio/pull/8479#issuecomment-7541974730)里给了两个补丁，都以 `250002e8` 为底，可以单独打也可以叠加。

边沿那个（`e4f23379`）保留捷径，只把 `driver_fresh` 从 `bool` 改成 `AtomicBool`（`EventLoop` 要 `Sync`），并在 `next_sleep()` 里清成 false。要看清因果：`next_sleep()` 是把等待交给宿主的时刻，宿主可能据此 poll 并拿走边沿，所以这次调用之后，下一次 tick 不能再凭旧标志跳过 driver。park 的快路径不经过 `next_sleep()`，原本的 `tick_after_a_park_that_woke_tasks_runs_them_first` 仍然成立；`next_sleep()` 的返回值不看这个标志，重复或跨线程调用最多多 poll 一次，不会少。

暂停时钟那个（`40805857`）把 `can_auto_advance`/`auto_advance` 加到 driver handle 上：没有活的时候，tick 在自己的 driver turn 之前把时钟推到下一个计时器（`tick(0)` 也包括），`next_sleep()` 在暂停且有计时器时报告 ZERO；`spawn_blocking` 与上一 turn 之后的唤醒仍然压住它。

作者后来没有继续修补它们，而是重排了 turn 的执行结构。

## 合并后的方案：删掉标志，而不是再清一次

12-10 作者回音：`tick()` 现在每次都转 driver，`driver_fresh` 整块删掉，优化改由新的公开 API `park_and_tick()` 承担；暂停时钟由 driver turn 之后、`run_batch` 之前的 `auto_advance` 推进。

到 `af6d2715` 的复核 head，`batch()` 的顺序是这样：

```rust
let (core, out) = driver(context, core, turn);
let core = context.auto_advance(core, turn);
let (core, ran) = context.run_batch(core, max_tasks);
```

`auto_advance` 在 `turn.unparked` 或 `self.has_pending_work(&core)` 为真时直接返回，否则调 `time.auto_advance(&driver.clock)`：只有时钟处于 `Paused` 才取下一个超时并 `advance`，再处理到期计时器。`BlockingSchedule::new` 调 `clock.inhibit_auto_advance()`（计数 +1），释放时 `allow_auto_advance()` 并 `unpark`；计数不为 0 时 `clock.state()` 是 `PausedInhibited`，所以 `next_sleep()` 照常返回真实超时，tick 也不把时钟推过去。这样 `spawn_blocking` 在跑时不会把暂停时钟推进，测试 `spawn_blocking_holds_a_paused_clock` 里 `next_sleep()` 得回 `Some(20ms)`。

`tick` 每次都转 driver，不再存在“上一次留下任务就跳过 driver”的标志。想把等待交回 Tokio 自己时，用 `park_and_tick()`：park 的等待就是 driver turn，之后直接进入任务批次，不像 `park` 后再 `tick` 那样多轮一次 driver。

旧补丁 `e4f23379`/`40805857` 没有用上，是因为 `driver_fresh` 和 turn 的结构被整个取代，不是合并冲突。`af6d2715` 是复核 head，不是合并提交；合并提交是 `1f8d97c7`（2026-12-19，父提交 `7f8f1b08`）。

| 场景 | `250002e8` | 合并后的结构 |
| --- | --- | --- |
| 宿主等待 `event_fd` | `next_sleep()` 不清 `driver_fresh` | 没有该标志，`tick` 每次转 driver |
| 由 Tokio 等待 | `park` + `tick` 可能多轮 driver | `park_and_tick()` 只轮一次 |
| 暂停时钟 + idle `tick` | 不推进 | driver turn 后推进，受 unpark/pending work 抑制 |

## 复核记录

12-09 打上两个旧补丁后，新增测试在 `250002e8` 上红、打补丁后绿：边沿用例只在 Linux 上跑，暂停时钟三例（callback 宿主、descriptor 宿主、`spawn_blocking` 压住推进）都过；`rt_event_loop` Linux 52/52、Windows 32/32，lib 219/219；`time_pause`、`rt_time_start_paused` 与 `test_clock` 不变，loom `current_thread::event_loop` 6/6。`cargo check -Dwarnings` 在 `rt`、`rt,test-util`、`full`、`full,test-util`（带与不带 `tokio_unstable`）下都过，rustfmt、clippy 干净。

12-11 复核 `af6d2715`：Linux `rt_event_loop` 51/51、Windows 31/31；作者新加了 `edge_taken_by_the_host_is_answered_by_a_tick`、`tick_zero_turns_the_driver_with_ready_work`、`paused_clock_advances_in_an_idle_tick` 与 `spawn_blocking_holds_a_paused_clock`；探针 A–F 全绿（E 是暂停时钟 tick 宿主两次 tick 完成），压力 G/H 全绿（3.2 万次 spawn 39.7ms、20 万轮宿主自唤醒 651ms）。

合并提交里，`edge_taken_by_the_host_is_answered_by_a_tick` 把边沿这条路径钉住了：`tick(0)` 留下一个空任务时 `next_sleep()` 为 ZERO，宿主 `wait(Duration::ZERO)` 先走一次零超时等待；对端写一个字节后，宿主 `wait(10s)` 收到边沿，随后的 `drain()` 把两个任务都跑完，`next_sleep()` 回到 None。`tick_zero_turns_the_driver_with_ready_work` 盯的是零任务 tick：暂停时钟下先让一个 `yield_now` 任务留在队列里，手动把时钟拨过 1ms，`tick(0)` 仍要转 driver，把到期的计时器唤醒。

## 复现与版本

探针只针对 Linux，并对应 `250002e8`。把文章目录里的 `probe_evloop.rs`、`probe_evloop_wake.rs` 复制到 tokio 工作树的 `tokio/tests/`，再用 `full,test-util` 和 `tokio_unstable` 运行：

```sh
export RUSTFLAGS='--cfg tokio_unstable'
cargo test -p tokio --features full,test-util --test probe_evloop -- --nocapture --test-threads=1
cargo test -p tokio --features full,test-util --test probe_evloop_wake -- --nocapture --test-threads=1
```

最终版本可跑上游的 `rt_event_loop` 测试，重点是 `edge_taken_by_the_host_is_answered_by_a_tick`、`tick_zero_turns_the_driver_with_ready_work`、`paused_clock_advances_in_an_idle_tick` 和 `spawn_blocking_holds_a_paused_clock`：

```sh
export RUSTFLAGS='--cfg tokio_unstable'
cargo test -p tokio --features full,test-util --test rt_event_loop
```

两组数字出自 2026-12-09（打两个旧补丁后）与 12-11（复核 `af6d2715`）的实跑记录。

**把等待交给宿主之后，下一次 `tick` 必须还能轮到 driver；暂停的时钟不能指望宿主真实等待来推进。**

上游：`tokio-rs/tokio`，[#8479](https://github.com/tokio-rs/tokio/pull/8479)（父提交 [`7f8f1b08f8804a3ebc0b237f8cbf1ecb6bb8db01`](https://github.com/tokio-rs/tokio/commit/7f8f1b08f8804a3ebc0b237f8cbf1ecb6bb8db01)，合并提交 [`1f8d97c74d7f0d86201b804ee7dc39a5a53cce2e`](https://github.com/tokio-rs/tokio/commit/1f8d97c74d7f0d86201b804ee7dc39a5a53cce2e)，2026-12-19）。

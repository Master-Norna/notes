# Writing 2 GiB, stalled 4,096 bytes short: tokio takes a `MAX_RW_COUNT` truncation for a full buffer

Hand a 2 GiB buffer to `TcpStream::write_all` while the peer keeps reading, and after 8 seconds it still has not returned. strace shows a single large `sendto`:

```text
sendto(..., 2147483648, MSG_NOSIGNAL, ...) = 2147479552
```

2,147,479,552 = `INT_MAX & PAGE_MASK`, `MAX_RW_COUNT` on x86_64 with 4 KiB pages. The kernel chops off 4,096 bytes; the peer receives 2,147,479,552 bytes, and the remaining 4,096 bytes see no second `sendto` during those 8 seconds.

tokio's `poll_write` clears write readiness after a short write — the syscall-saving optimization #4970 added in 2022, treating a short write as evidence of a full buffer. But this short write is not a full buffer: the kernel clamps the length before copying, and the send buffer has room the whole time. This kind of short write never sets `SOCK_NOSPACE`; when the peer reads the data and the ACK comes back, `tcp_check_space` looks once at the unset `SOCK_NOSPACE` and returns, so no `EPOLLOUT` edge is produced. Under EPOLLET, the waiter never wakes up.

On December 19, 2026, the write-side #8924 and the read-side #8931 merged into tokio, closing #8923 and #8928 the same day. The fix adds a 1 GiB threshold to that optimization: a read or write that returns fewer bytes than 1 GiB still means "short write, buffer full; short read, queue empty"; at 1 GiB and above, readiness is kept.

## 1. `sendto` stops at 2,147,479,552

`MAX_RW_COUNT` is defined on a single line ([include/linux/fs.h:2544](https://github.com/torvalds/linux/blob/v6.8/include/linux/fs.h#L2544)):

```c
#define MAX_RW_COUNT (INT_MAX & PAGE_MASK)
```

With 4 KiB pages that is 2,147,479,552 (2 GiB − 4,096); with 64 KiB pages, 2,147,418,112 (2 GiB − 65,536). Linux puts this cap on the length of a single `read` / `write`. For `sendto` the clamp happens before the copy: `__sys_sendto` first calls [`import_ubuf`](https://github.com/torvalds/linux/blob/v6.8/lib/iov_iter.c#L1349-L1358), which turns `len > MAX_RW_COUNT` into `MAX_RW_COUNT` ([net/socket.c:2168](https://github.com/torvalds/linux/blob/v6.8/net/socket.c#L2168)); the `write(2)` path is clamped in the VFS (`vfs_write`), and this experiment uses `sendto`.

The reproduction environment is WSL2 (kernel 6.18.33, x86_64, 4 KiB pages), base is tokio `c0187b1b`. First, root has to raise the `tcp_wmem` ceiling:

```text
sysctl -w net.ipv4.tcp_wmem="4096 2147483647 2147483647"
```

Then run the program from #8923: a 2 GiB `write_all` with the peer reading continuously through a 1 MiB buffer, wrapped in an 8-second `timeout`. Output on base:

```text
WRITE_RESULT=ELAPSED stalled
RECV=2147479552 (want 2147483648)
```

strace has one large sendto and no second one within 8 seconds; the same trace shows the `epoll_ctl(... {events=EPOLLIN|EPOLLOUT|EPOLLRDHUP|EPOLLET, ...})` that mio registers. The tree with the first #8924 revision (unconditionally dropping the readiness clear) finishes in 1.42 seconds; Option 1, which clamps a single write to 1 GiB, is two 1 GiB sendto calls and 1.37 seconds.

This is not "anything over 2 GiB stalls". The same program writes to the end in two other configurations: with the default `tcp_wmem` (max 4 MiB) it finishes in 2.37 seconds, sendto pieces of 3.5–4.1 MiB; with the issue author's 1 GiB `tcp_wmem` ceiling we ran it twice and the first sendto was 1,929,086,416 and 2,129,462,104, neither reaching the clamp, and neither stalled. To reproduce reliably, the send buffer must be large enough to hold roughly `MAX_RW_COUNT` in one call — on this machine, `tcp_wmem` raised to `INT_MAX`. The exact boundary has to do with skb truesize accounting and is not a clean line; what is confirmed is that the stall appears reliably in this configuration.

## 2. After a short write, who is supposed to wake the waiter

Before the merge, this check in `poll_write` lives in `tokio/src/io/poll_evented.rs` ([c0187b1b, lines 300–302](https://github.com/tokio-rs/tokio/blob/c0187b1b035d88c25f42d1fc3e60011791ad8196/tokio/src/io/poll_evented.rs#L300-L302)):

```rust
if 0 < n && n < buf.len() {
    self.registration.clear_readiness(evt);
}
```

It compiles only under edge-triggered selectors like epoll / kqueue (the `cfg` list is the same one the read side uses). The comment above it gives the reasoning: for a Unix socket, writing only part of the buffer is enough to say the send buffer is full. This came in with #4970; without it, every short write would be followed by another `write` on the next poll, stopping only at `EAGAIN`.

For a short write caused by a full buffer, the kernel backs that inference. `tcp_sendmsg_locked` checks `sk_stream_memory_free` before allocating a new skb and jumps to `wait_for_space` when it is short ([net/ipv4/tcp.c:1292-1293](https://github.com/torvalds/linux/blob/v6.8/net/ipv4/tcp.c#L1292-L1293)), where the first thing it does is `set_bit(SOCK_NOSPACE, ...)`. When the peer reads and the ACK comes back, `tcp_check_space` goes further only if `SOCK_NOSPACE` is set ([net/ipv4/tcp_input.c:5639-5649](https://github.com/torvalds/linux/blob/v6.8/net/ipv4/tcp_input.c#L5639-L5649)):

```c
void tcp_check_space(struct sock *sk)
{
	/* pairs with tcp_poll() */
	smp_mb();
	if (sk->sk_socket &&
	    test_bit(SOCK_NOSPACE, &sk->sk_socket->flags)) {
		tcp_new_space(sk);
		...
	}
}
```

`tcp_new_space` ends by calling `sk_stream_write_space`, which clears `SOCK_NOSPACE` and wakes `EPOLLOUT` ([net/core/stream.c:30-47](https://github.com/torvalds/linux/blob/v6.8/net/core/stream.c#L30-L47)). The kernel even leaves a comment in `sk_stream_wait_memory`'s `EAGAIN` branch (`do_eagain`) that spells out the contract ([stream.c:172-177](https://github.com/torvalds/linux/blob/v6.8/net/core/stream.c#L172-L177)):

```c
	/* Make sure that whenever EAGAIN is returned, EPOLLOUT event can
	 * be generated later.
	 * When TCP receives ACK packets that make room, tcp_check_space()
	 * only calls tcp_new_space() if SOCK_NOSPACE is set.
	 */
	set_bit(SOCK_NOSPACE, &sk->sk_socket->flags);
```

A short write truncated by `MAX_RW_COUNT` skips the first step: the length loses 4,096 bytes before entering the copy loop, the send buffer is never full, `sk_stream_memory_free` stays true, `wait_for_space` never runs, and **`SOCK_NOSPACE` is never set**. When the peer reads the data, `tcp_check_space` sees `SOCK_NOSPACE` unset and returns immediately; `tcp_new_space`, `sk_stream_write_space` and `EPOLLOUT` never happen.

So each side gets half of it right: tokio clears write readiness on a short write, and the kernel, seeing no NOSPACE, sees no reason to wake anyone. EPOLLET only honors a new edge, and the next `poll_write` stays Pending.

![The same short-write check facing two paths: the buffer-full path is backed by SOCK_NOSPACE, the MAX_RW_COUNT-truncated path is not](assets/fig1_short_write_lanes.png)

## 3. The read side: a short read is not an empty read

`PollEvented::poll_read_inner` makes the same inference, written `short_read_means_drained && 0 < n && n < len` (pre-merge [poll_evented.rs:246-248](https://github.com/tokio-rs/tokio/blob/c0187b1b035d88c25f42d1fc3e60011791ad8196/tokio/src/io/poll_evented.rs#L246-L248)). `poll_read` passes true; `poll_read_pipe` passes false — the exception #8593 added for packet-mode pipes (#7051): one read returns one packet, and a short read does not mean the queue is drained.

The socket read side has no such exception. Moving the same hole to the read direction first requires the receive queue to exceed `MAX_RW_COUNT`. UDS has no TCP window, so it can. On WSL2, with `rmem_max` / `wmem_max` raised to 2e9 and `SO_RCVBUF` / `SO_SNDBUF` set to their effective value 2,147,483,640: the writer pushes 40 × 64 MiB (2.5 GiB) in a row and then goes completely quiet, and the reader reads with a 2 GiB buffer:

| case | read1 | read2 |
| --- | --- | --- |
| base | 2147479552 (= MAX_RW_COUNT) | ELAPSED STALLED |
| base, writer shut down | 2147479552 | 536875008 RECOVERED |
| base, short-read clear disabled | 2147479552 | 536875008 RECOVERED |
| TCP, base | 855521840 | 249056 RECOVERED |

The "writer shut down" row is the corroboration: the writer shuts down after read1, and the hangup edge (UDS closing has none of TCP's FIN; the kernel gives EPOLLRDHUP / EPOLLHUP) releases the stranded 536,875,008 bytes — exactly 2.5 GiB − MAX_RW_COUNT, showing the data was sitting in the queue all along and only a new EPOLLIN edge was missing. The "short-read clear disabled" row confirms the cause: change the `true` at that `poll_read` call to `false` (the existing `poll_read_pipe` behavior) and read2 immediately returns the same 536,875,008 bytes. Neither #8924 nor Option 1 covers the read side: `read_uds` on both trees stops at read2 just the same.

TCP's read side did not reproduce. Window scaling tops out at 14 bits, and the maximum advertised window `65535 << 14` ≈ 1.07 GiB is smaller than `MAX_RW_COUNT`; the last row of the table reads TCP with a 2 GiB buffer, read1 is only 855,521,840 bytes, read2 returns 249,056 bytes, and the whole run finishes in 2.62 seconds.

The UDS write side does not stall either: `unix_write_space` looks at `unix_writable()` (`(wmem_alloc << 2) <= sndbuf`) and is not gated on `SOCK_NOSPACE`; a 2 GiB `UnixStream::write_all` finishes in 1.07 seconds. The write-side stall belongs to TCP alone.

## 4. The merged threshold: clear only below 1 GiB

Both fixes follow one idea. The read side #8931 (ThanhNguyxn07) first wrote the condition as `0 < n && n < len && n < 1 << 30`: a short read below 1 GiB cannot have hit the kernel cap, so readiness is still cleared; at 1 GiB and above it is kept. In review Darksonn had the author drop the original Linux/Android `cfg` so the line applies to every platform — macOS std clamps a single read at `c_int::MAX` and FreeBSD at `INT_MAX`, which truncates just the same.

The write side #8924 (go-bai) initially removed the short-write readiness clear unconditionally, Option 2 in the issue. Darksonn replied that the optimization is important for normal writes and he did not want to remove it unconditionally; it could skip the clear only when the write goes past a very large threshold, say 1 GiB; then pushed a commit that put the write side on the same check ([merged poll_evented.rs:325-329](https://github.com/tokio-rs/tokio/blob/f0ca88f57a880db215b71870ac7e488f52c27967/tokio/src/io/poll_evented.rs#L325-L329)):

```rust
fn short_io_clears_readiness(n: usize, len: usize) -> bool {
    // The OS or standard library can cap a single read or write. Below
    // 1 GiB, an I/O call cannot have hit those caps.
    0 < n && n < len && n < 1 << 30
}
```

Both `poll_read_inner` and `poll_write` call it. The same commit adds a unit test: with `len = 1 << 31`, `len - 1`, `len - 4096` and `len - 65536` are not cleared, and 512 is cleared as before.

The threshold keeps #4970's benefit for normal writes. On the head of #8924's unconditional version (`71de6acb`) we counted syscalls under real backpressure: the reader sleeps 200 µs after every 64 KiB, the writer sends 256 MiB in 64 KiB writes. Base is 4,276 sendto calls and 0 EAGAIN; the unconditional version 5,753 with 827 EAGAIN; Option 1 4,278, essentially level with base's 4,276. The +1,477 is the rise in total syscalls (+34.5%); 827 is only the EAGAIN count inside it, and the two measures should not be mixed. The wall time of this slow-reader run (about 5.7 seconds) is pinned by the reader's sleeps and cannot show the extra CPU cost on the write side; what is confirmed is that the unconditional version adds one immediate-retry sendto after every backpressured short write, while the 1 GiB threshold leaves small writes like 64 KiB in the optimization as before.

In merge order #8931 came first (13:35 UTC) and #8924 later (14:06 UTC); #8924's parent commit is #8931's merge commit `d74652fd`. On `f0ca88f5`, the read and write call sites both call the same `short_io_clears_readiness`.

**A short write only says that this call did not cover the requested length; it does not say the buffer is full.** The kernel can come up short because of a length cap, with the buffer untouched and `SOCK_NOSPACE` never set. Next time you see an inference like "short write ⇒ buffer full" or "short read ⇒ queue empty", ask first: besides buffer state, what else can make this I/O short?

## How to reproduce

The experiment program is [`probe-maxrwc.rs`](probe-maxrwc.rs); its modes are `write` (the TCP 2 GiB write from the top), `write_uds`, `read_uds`, `read_tcp`, `backpressure` and `backpressure_slow` (the slow-reader count in section 4). Put it as `src/main.rs` in a binary crate that depends on a tokio working tree (base `c0187b1b`; to measure the fix, check out merge commit `f0ca88f5`), with tokio features `rt-multi-thread`, `macros`, `net`, `io-util`, `time`, `sync`, plus `libc`.

The write side and the UDS read side each need one root sysctl:

```text
sysctl -w net.ipv4.tcp_wmem="4096 2147483647 2147483647"
sysctl -w net.core.rmem_max=2000000000 net.core.wmem_max=2000000000
```

Output on WSL2 (kernel 6.18.33, x86_64, 4 KiB pages):

```text
base       write      WRITE_RESULT=ELAPSED stalled   RECV=2147479552 (want 2147483648)
#8924 rev1 write      WRITE_RESULT=OK no stall        1.42s
Option 1   write      WRITE_RESULT=OK no stall        1.37s  sendto=1 GiB + 1 GiB
base       read_uds   read1=2147479552 → read2=ELAPSED STALLED
norclr     read_uds   read1=2147479552 → read2=536875008 RECOVERED
```

- [#8923: write-side issue and reproduction program](https://github.com/tokio-rs/tokio/issues/8923) / [#8924: write-side PR](https://github.com/tokio-rs/tokio/pull/8924)
- [#8928: read-side issue](https://github.com/tokio-rs/tokio/issues/8928) / [#8931: read-side PR](https://github.com/tokio-rs/tokio/pull/8931)
- [#4970: the commit c2612b44 that added the short-write clear](https://github.com/tokio-rs/tokio/commit/c2612b446f4886ef45ccd3bde7de88ecafc8f7bb)
- [#7051: packet-mode pipes, the read-side short-read exception](https://github.com/tokio-rs/tokio/issues/7051) / [#8593: poll_read_pipe](https://github.com/tokio-rs/tokio/pull/8593)

Upstream: `tokio-rs/tokio`, [#8931](https://github.com/tokio-rs/tokio/pull/8931) (parent commit [`bad86eab`](https://github.com/tokio-rs/tokio/commit/bad86eabe882835dcf0eaf25c2d7ff688843fba6), merge commit [`d74652fd`](https://github.com/tokio-rs/tokio/commit/d74652fd46004bc4e071f925a68837cf1e1b8f65)), [#8924](https://github.com/tokio-rs/tokio/pull/8924) (parent commit [`d74652fd`](https://github.com/tokio-rs/tokio/commit/d74652fd46004bc4e071f925a68837cf1e1b8f65), merge commit [`f0ca88f5`](https://github.com/tokio-rs/tokio/commit/f0ca88f57a880db215b71870ac7e488f52c27967)).

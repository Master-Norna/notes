# 写 2 GiB，卡在最后 4,096 字节：tokio 把 `MAX_RW_COUNT` 的截断当成了缓冲满

一个 2 GiB 的缓冲区交给 `TcpStream::write_all`，对端一直在读，8 秒之后还是没有返回。strace 里只有一次大 `sendto`：

```text
sendto(..., 2147483648, MSG_NOSIGNAL, ...) = 2147479552
```

2,147,479,552 = `INT_MAX & PAGE_MASK`，x86_64 4 KiB 页下的 `MAX_RW_COUNT`。内核这一刀截掉 4,096 字节；对端收到的是 2,147,479,552 字节，剩下的 4,096 字节在这 8 秒里没有第二次 `sendto`。

tokio 的 `poll_write` 在看到短写之后清掉了写就绪——那是 #4970 在 2022 年加的省系统调用优化，把短写当作「缓冲满」的证据。可这一次短写不是缓冲满：内核在拷贝之前就把长度钳住了，发送缓冲从头到尾有空。这种短写不会置 `SOCK_NOSPACE`；对端读走数据、ACK 回来时，`tcp_check_space` 看一眼没置位的 `SOCK_NOSPACE` 就返回，不会有 `EPOLLOUT` 边沿。EPOLLET 之下，等待者永远醒不过来。

2026 年 12 月 19 日，写侧 #8924 与读侧 #8931 合入 tokio，同一天关闭了 #8923 与 #8928。改法是给这条优化加一个 1 GiB 阈值：一次读写返回的字节数不到 1 GiB，照旧「短写即满、短读即空」；到了 1 GiB 及以上，保留就绪。

## 一、`sendto` 只到 2,147,479,552

`MAX_RW_COUNT` 的定义只有一行（[include/linux/fs.h:2544](https://github.com/torvalds/linux/blob/v6.8/include/linux/fs.h#L2544)）：

```c
#define MAX_RW_COUNT (INT_MAX & PAGE_MASK)
```

4 KiB 页下是 2,147,479,552（2 GiB − 4,096），64 KiB 页下是 2,147,418,112（2 GiB − 65,536）。Linux 对一次 `read` / `write` 的长度都有这个上限。`sendto` 的钳制发生在拷贝之前：`__sys_sendto` 先调 [`import_ubuf`](https://github.com/torvalds/linux/blob/v6.8/lib/iov_iter.c#L1349-L1358)，`len > MAX_RW_COUNT` 就改成 `MAX_RW_COUNT`（[net/socket.c:2168](https://github.com/torvalds/linux/blob/v6.8/net/socket.c#L2168)）；`write(2)` 那条路的钳制在 VFS 里（`vfs_write`），这次实验用的是 `sendto`。

复现环境是 WSL2（内核 6.18.33，x86_64，4 KiB 页），base 是 tokio `c0187b1b`。先要 root 把 `tcp_wmem` 的上限拉大：

```text
sysctl -w net.ipv4.tcp_wmem="4096 2147483647 2147483647"
```

再跑 #8923 里的那段程序：2 GiB 的 `write_all`，对端用 1 MiB 缓冲一直读，外面套 8 秒 `timeout`。base 上的输出：

```text
WRITE_RESULT=ELAPSED stalled
RECV=2147479552 (want 2147483648)
```

strace 里就一条大 sendto，8 秒内没有下一条；同一份 trace 里能看到 mio 注册的 `epoll_ctl(... {events=EPOLLIN|EPOLLOUT|EPOLLRDHUP|EPOLLET, ...})`。打上 #8924 初版（无条件删掉清就绪）的树 1.42 秒写完；把单次写钳到 1 GiB 的 Option 1 是两条 1 GiB 的 sendto，1.37 秒。

这不是「超过 2 GiB 就卡」。另外两个配置里同一程序都正常写完了：默认 `tcp_wmem`（max 4 MiB）2.37 秒完成，sendto 是 3.5–4.1 MiB 的分片；issue 里作者用的 `tcp_wmem` 上限 1 GiB，我们跑了两次，首次 sendto 分别是 1,929,086,416 与 2,129,462,104，都没到钳制量，也就没有卡。要稳定复现，得让发送缓冲大到能在一次调用里装下 `MAX_RW_COUNT` 左右的量——在这台机上是把 `tcp_wmem` 拉到 `INT_MAX`。准确的界跟 skb 的 truesize 记账有关，不是一条干净的线；能确认的是这个配置下停滞稳定出现。

## 二、短写之后，谁负责叫醒

合并之前，`poll_write` 的这段判断在 `tokio/src/io/poll_evented.rs` 里（[c0187b1b，300–302 行](https://github.com/tokio-rs/tokio/blob/c0187b1b035d88c25f42d1fc3e60011791ad8196/tokio/src/io/poll_evented.rs#L300-L302)）：

```rust
if 0 < n && n < buf.len() {
    self.registration.clear_readiness(evt);
}
```

它只在 epoll / kqueue 这些边沿触发的选择器下编译（`cfg` 列表与读侧保持同一份）。上面的注释给这条推断写了理由：对 Unix 的 socket 来说，只写出一部分，就足以说明发送缓冲满了。这是 #4970 加进来的；不这么做，每次短写之后的下一次 poll 都会再调一次 `write`，撞上 `EAGAIN` 才停。

对「缓冲满」的短写，这个推断有内核接着。`tcp_sendmsg_locked` 在分配新 skb 前查 `sk_stream_memory_free`，不够就跳到 `wait_for_space`（[net/ipv4/tcp.c:1292-1293](https://github.com/torvalds/linux/blob/v6.8/net/ipv4/tcp.c#L1292-L1293)），那里第一件事就是 `set_bit(SOCK_NOSPACE, ...)`。等对端读走、ACK 回来，`tcp_check_space` 只在 `SOCK_NOSPACE` 置位时才往下走（[net/ipv4/tcp_input.c:5639-5649](https://github.com/torvalds/linux/blob/v6.8/net/ipv4/tcp_input.c#L5639-L5649)）：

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

`tcp_new_space` 最后调 `sk_stream_write_space`，后者清掉 `SOCK_NOSPACE` 并唤醒 `EPOLLOUT`（[net/core/stream.c:30-47](https://github.com/torvalds/linux/blob/v6.8/net/core/stream.c#L30-L47)）。内核在 `sk_stream_wait_memory` 的 `EAGAIN` 分支（`do_eagain`）里还留了一段注释，把这份契约写明（[stream.c:172-177](https://github.com/torvalds/linux/blob/v6.8/net/core/stream.c#L172-L177)）：

```c
	/* Make sure that whenever EAGAIN is returned, EPOLLOUT event can
	 * be generated later.
	 * When TCP receives ACK packets that make room, tcp_check_space()
	 * only calls tcp_new_space() if SOCK_NOSPACE is set.
	 */
	set_bit(SOCK_NOSPACE, &sk->sk_socket->flags);
```

被 `MAX_RW_COUNT` 截断的短写，把第一步绕过去了：长度在进拷贝循环之前就少了 4,096 字节，发送缓冲始终没有满过，`sk_stream_memory_free` 一直是 true，`wait_for_space` 没执行，**`SOCK_NOSPACE` 没置位**。对端读走数据时，`tcp_check_space` 看到的是没置位的 `SOCK_NOSPACE`，直接返回；`tcp_new_space`、`sk_stream_write_space`、`EPOLLOUT` 一个都没有发生。

于是两边各自做对了一半：tokio 按短写清了写就绪，内核按「没有 NOSPACE」认为不必叫醒。EPOLLET 只认新的边沿，下一次 `poll_write` 停在 Pending。

![同一个短写判断，对着两种来路：缓冲满的那一路有 SOCK_NOSPACE 接着，被 MAX_RW_COUNT 截断的那一路没有](assets/fig1_short_write_lanes.png)

## 三、读的方向：短读不等于读空

`PollEvented::poll_read_inner` 里是同一条推断，条件写作 `short_read_means_drained && 0 < n && n < len`（合并前的 [poll_evented.rs:246-248](https://github.com/tokio-rs/tokio/blob/c0187b1b035d88c25f42d1fc3e60011791ad8196/tokio/src/io/poll_evented.rs#L246-L248)）。`poll_read` 传 true；`poll_read_pipe` 传 false——后者是 #8593 给 packet 模式管道开的例外（#7051）：一次 read 只返回一个包，短读不代表读空。

socket 的读侧没有这层例外。同一个口子换到读这边，要先让接收队列超过 `MAX_RW_COUNT`。UDS 没有 TCP 的窗口，做得到。WSL2 上把 `rmem_max` / `wmem_max` 抬到 2e9，`SO_RCVBUF` / `SO_SNDBUF` 设到生效值 2,147,483,640：写端连着塞 40 × 64 MiB（2.5 GiB）之后彻底安静，读端拿一个 2 GiB 的缓冲读：

| 组 | read1 | read2 |
| --- | --- | --- |
| base | 2147479552（= MAX_RW_COUNT） | ELAPSED STALLED |
| base，写端 shutdown | 2147479552 | 536875008 RECOVERED |
| base，禁用短读清就绪 | 2147479552 | 536875008 RECOVERED |
| TCP，base | 855521840 | 249056 RECOVERED |

「写端 shutdown」那行是旁证：写端在 read1 之后 shutdown，hangup 边沿（UDS 的关闭没有 TCP 那种 FIN，内核给的是 EPOLLRDHUP / EPOLLHUP）把滞留的 536,875,008 字节放了出来——它正好是 2.5 GiB − MAX_RW_COUNT，说明数据一直排在队列里，只是没有新的 EPOLLIN 边沿。「禁用短读清就绪」那行是根因确认：把 `poll_read` 那处的 `true` 改成 `false`（等同 `poll_read_pipe` 的既有行为），read2 立刻读回同样的 536,875,008 字节。#8924 与 Option 1 都不覆盖读侧：这两个树上的 `read_uds` 一样停在 read2。

TCP 的读侧没有复现。窗口缩放最多 14 位，最大广告窗口 `65535 << 14` ≈ 1.07 GiB，比 `MAX_RW_COUNT` 小；上表最后一行拿 2 GiB 的缓冲去读 TCP，read1 只有 855,521,840 字节，read2 返回 249,056 字节，整个过程 2.62 秒跑完。

UDS 的写侧也不卡：`unix_write_space` 看的是 `unix_writable()`（`(wmem_alloc << 2) <= sndbuf`），不受 `SOCK_NOSPACE` 门控；2 GiB 的 `UnixStream::write_all` 1.07 秒写完。写侧的停滞是 TCP 自己的。

## 四、合进去的阈值：1 GiB 以下才清

两条修法是一条思路。读侧 #8931（ThanhNguyxn07）先把条件写成 `0 < n && n < len && n < 1 << 30`：低于 1 GiB 的短读撞不上内核的上限，照旧清就绪；1 GiB 及以上保留。Darksonn 在 review 里让作者去掉原来的 Linux/Android `cfg`，让这条界限对所有平台生效——macOS 的 std 把单次读钳到 `c_int::MAX`，FreeBSD 钳到 `INT_MAX`，也一样会截断。

写侧 #8924（go-bai）最初是无条件删掉短写清就绪，也就是 issue 里的 Option 2。Darksonn 的回复是这条优化对普通写很重要，不想无条件删，可以只在写超过一个很大的阈值（比如 1 GiB）时跳过清就绪；随后推了一个提交，把写侧也改成同一个判断（[合并版 poll_evented.rs:325-329](https://github.com/tokio-rs/tokio/blob/f0ca88f57a880db215b71870ac7e488f52c27967/tokio/src/io/poll_evented.rs#L325-L329)）：

```rust
fn short_io_clears_readiness(n: usize, len: usize) -> bool {
    // The OS or standard library can cap a single read or write. Below
    // 1 GiB, an I/O call cannot have hit those caps.
    0 < n && n < len && n < 1 << 30
}
```

`poll_read_inner` 与 `poll_write` 都调它。同一个提交还带了一个单测：`len = 1 << 31` 时，`len - 1`、`len - 4096`、`len - 65536` 都不清，512 照旧清。

阈值保住了 #4970 对普通写的收益。我们在 #8924 无条件版的 head（`71de6acb`）上量过真背压下的系统调用数：读端每 64 KiB 睡 200 µs，写端把 256 MiB 分 64 KiB 写。base 是 4,276 次 sendto、0 次 EAGAIN；无条件版 5,753 次、其中 827 次 EAGAIN；Option 1 是 4,278 次，和 base 的 4,276 基本持平。+1,477 是总系统调用数的增幅（+34.5%），827 只是其中的 EAGAIN 次数，两个口径不要混。这组慢读者的总时长（约 5.7 秒）被读端的 sleep 锁死，量不出写侧多出来的 CPU 开销；能确认的是无条件版给每一次背压短写都加了一次立即重试的 sendto，而 1 GiB 阈值把 64 KiB 这类小写原样留在优化里。

合入顺序上 #8931 在前（13:35 UTC），#8924 在后（14:06 UTC）；#8924 的父提交就是 #8931 的合并提交 `d74652fd`。在 `f0ca88f5` 上，读、写两个调用点调的是同一个 `short_io_clears_readiness`。

**短写只是说这一次调用没有把请求的长度走完，它没有说缓冲满了。** 内核可以因为长度上限少给一截，缓冲区没动过，`SOCK_NOSPACE` 没置过。下次看到「短写 ⇒ 缓冲满」「短读 ⇒ 读空」这类推断，先问一句：能让这次 I/O 变短的，除了缓冲状态还有什么？

## 怎么复现

实验程序在 [`probe-maxrwc.rs`](probe-maxrwc.rs)，模式有 `write`（题述的 TCP 2 GiB 写）、`write_uds`、`read_uds`、`read_tcp`、`backpressure` 与 `backpressure_slow`（第四节那组慢读者计数）。把它当作 `src/main.rs` 放进一个二进制 crate，依赖 tokio 的工作树（base 用 `c0187b1b`；要测修后就把合并提交 `f0ca88f5` 检出），tokio 打开 `rt-multi-thread`、`macros`、`net`、`io-util`、`time`、`sync` 特性，再加一个 `libc`。

写侧与 UDS 读侧各要一条 root 的 sysctl：

```text
sysctl -w net.ipv4.tcp_wmem="4096 2147483647 2147483647"
sysctl -w net.core.rmem_max=2000000000 net.core.wmem_max=2000000000
```

在 WSL2（内核 6.18.33，x86_64，4 KiB 页）上的输出：

```text
base       write      WRITE_RESULT=ELAPSED stalled   RECV=2147479552 (want 2147483648)
#8924初版  write      WRITE_RESULT=OK no stall        1.42s
Option 1   write      WRITE_RESULT=OK no stall        1.37s  sendto=1 GiB + 1 GiB
base       read_uds   read1=2147479552 → read2=ELAPSED STALLED
norclr     read_uds   read1=2147479552 → read2=536875008 RECOVERED
```

- [#8923：写侧 issue 与复现程序](https://github.com/tokio-rs/tokio/issues/8923) / [#8924：写侧 PR](https://github.com/tokio-rs/tokio/pull/8924)
- [#8928：读侧 issue](https://github.com/tokio-rs/tokio/issues/8928) / [#8931：读侧 PR](https://github.com/tokio-rs/tokio/pull/8931)
- [#4970：短写清写就绪的提交 c2612b44](https://github.com/tokio-rs/tokio/commit/c2612b446f4886ef45ccd3bde7de88ecafc8f7bb)
- [#7051：packet 模式管道，读侧短读的例外](https://github.com/tokio-rs/tokio/issues/7051) / [#8593：poll_read_pipe](https://github.com/tokio-rs/tokio/pull/8593)

上游：`tokio-rs/tokio`，[#8931](https://github.com/tokio-rs/tokio/pull/8931)（父提交 [`bad86eab`](https://github.com/tokio-rs/tokio/commit/bad86eabe882835dcf0eaf25c2d7ff688843fba6)，合并提交 [`d74652fd`](https://github.com/tokio-rs/tokio/commit/d74652fd46004bc4e071f925a68837cf1e1b8f65)）、[#8924](https://github.com/tokio-rs/tokio/pull/8924)（父提交 [`d74652fd`](https://github.com/tokio-rs/tokio/commit/d74652fd46004bc4e071f925a68837cf1e1b8f65)，合并提交 [`f0ca88f5`](https://github.com/tokio-rs/tokio/commit/f0ca88f57a880db215b71870ac7e488f52c27967)）。

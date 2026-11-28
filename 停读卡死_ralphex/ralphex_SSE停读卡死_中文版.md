# 一个停读的 SSE 客户端冻住了 ralphex 的整个 run

ralphex 是一个开源的 LLM 编码执行框架（读 markdown 计划、让模型循环执行任务）；`--serve` 起来后，run 主 goroutine 把进度经 SSE 实时推到浏览器。问题在于：任何一个停止读取的 SSE 客户端——合盖的笔记本、冻住的标签页、挂掉的代理——都让下一次进度行把**整个 run 冻住**。它存在于每个现行发行版：web dashboard 由 PR [#17](https://github.com/umputun/ralphex/pull/17)（2026-01-25）落地，v0.4.0（2026-01-26）起共 71 个发行版，每一个都带着它，没有例外；修复（PR [#487](https://github.com/umputun/ralphex/pull/487)，2026-11-26 合并）还没随任何发行版出去。在下一次发行带上它之前，防线只有两条：一个 run 忽然不再出进度、机器本身没事时，先查开着 dashboard 的浏览器标签是不是死了；让机器休眠前，别把 dashboard 标签留在半冻结状态。

## 谁在等谁

`--serve` 时 run 的 logger 外面包着一层 `BroadcastLogger`：每条进度行先写终端，再原样推给该会话的 SSE 服务（broadcast_logger.go: 184-188）。每个会话一个 `sse.Server`，provider 是 go-sse 库的 `Joe`（session.go: 193-200）。

Joe 默认同步分发——库自己的注释这么写（v0.12.0 joe.go: 86-88）："Events are also sent synchronously to subscribers, so a blocking subscriber blocks the others." 内部是一个 select 循环：`Publish` 把事件丢进无缓冲 channel，循环取到事件、写进 10000 条重放缓冲，再对订阅者逐个 `Send` + `Flush`（joe.go: 242-261）：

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

那个 `Send` 一路落到 `ResponseWriter.Write`——一次 TCP 写。某个客户端不读了，写就阻塞，这个循环也走不出那个客户端；下一条 `Publish` 只能在无缓冲 channel 后面排队。

## 卡住的那一端：不会超时

客户端断连的常规姿势有三种：主动关（RST/FIN，写立刻报错）、读超时、keep-alive 到期被内核发 RST。合盖的笔记本三者都不占：TCP 连接还活着，接收窗口是零，**两边都不报错**，写就那么挂着。

复现只需要一个裸 socket：`SetReadBuffer(4096)`，发一次 `GET /events`，之后一个字节不读；服务端连发 32 KiB 事件。冻住时记下的 goroutine 堆栈（本机 Windows，省两帧内联与内部帧）：

```
go-sse.(*Joe).start                  joe.go:246
go-sse.(*Session).Flush              session.go:53
net/http.(*response).FlushError      server.go:1765
net/http.(*chunkWriter).flush        server.go:406
bufio.(*Writer).Flush                bufio.go:642
net.(*conn).Write                    net.go:208
internal/poll.(*FD).waitIO           [IO wait，永不返回]
```

PR 的 Linux 机器在第 4 个 32 KiB 事件上卡住（3 秒未返回）；本机内核多吸收一个，到第 5 个。第一个 `Publish` 卡住之后，后续每条进度行都在等它——PR 原文：the whole run stalls behind that client。

## 被拖走的

先是 run 本身：那个同步调用就从 run 主 goroutine 发出（PR 原文：the run's main loop for progress logging），冻住时 run 就停在那次日志调用上。

其次是 dashboard 的 5 秒心跳。`watcher.go` 用一个 5 秒 ticker 驱动 `RefreshStates`（watcher.go: 239-247），它逐个会话查状态；刚结束的会话要过 `StopTailing`，而 `StopTailing` 等 `feedDone`（session.go: 552），`feedDone` 要等负责该会话进度文件的 `feedEvents` 发完才关——`feedEvents` 逐条也走同一个 `Publish`（session.go: 652）。那个会话有一个停读客户端，`feedDone` 不关，`RefreshStates` 卡在循环里，所有会话下一次 active → completed 的切换跟着悬住。

还有一个不太显眼的：`handleEvents` 要等连接摘除才返回，带停读客户端的会话走到停机时限上，它的 5 秒 `Shutdown` 时间（server.go: 127）也耗在这条连接上。

## 它处理过，然后退化了

这类麻烦在 ralphex 自己的代码里不是没处理过。dashboard 功能由 PR [#17](https://github.com/umputun/ralphex/pull/17) 落地（2026-01-25）：那一版先写了自研 Hub/Buffer（两个合计约 220 行），注释原文 "log and track dropped SSE events for slow clients"，`Hub.DroppedEvents` 计数器还有专门的覆盖测试（0% → 100%）。同一个 PR 随后把它重构成 "replace the custom SSE implementation with go-sse library"——Hub 换成每会话一个 `sse.Server`，历史回放归 `FiniteReplayer`。换掉的两个能力是免阻塞发送与慢客户端驱逐，正好是这次 bug 的全部成分。

修复 #487 把"驱逐"放回来，只是驱逐点从应用层挪到了写的 deadline 上。

## 每次写，一个新 deadline

改在 `handleEvents`：`ResponseWriter` 包一层再交给 go-sse（合并树 server.go: 376）。包装是一个 struct 加工厂，核心两个方法——每次写与每次 flush 前用 `http.ResponseController` 设一个 10 秒 deadline：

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

关键细节是 `time.Now()`：**deadline 在每次写前刷新**。一直读的客户端不会等到 deadline——静默 30 秒再读回来，它的那次写带着新鲜的 10 秒。我做了个反事实：deadline 只设一次、不刷新——停读客户端照样被驱逐，但一个静默超过 deadline 2.5 倍的健康客户端也被误杀。合并版里那条 `TestServer_HandleEvents_ActiveClientStaysConnected` 就是冲着这种写法设的：事件间静默故意留得比 deadline 长，断连即失败。

停读客户端没有这份运气：写不出去的那次写等满 10 秒，`i/o timeout`，`Send` 报错，前面循环里的 `if err != nil` 支路执行——`removeSubscriber` 只摘掉这一个，发布继续。连带影响写在合并树的 const 注释里（server.go: 285-294）：分发是串行的，k 个停读客户端最多让一次 publish 延后 k × 10 秒，然后全被驱逐；10 秒"远比一个正常（几 KiB）事件所需时间长"。

两个容易栽的细节。包装保留了 `FlushError()`：go-sse 的 `getResponseWriter` 优先识别它，遮掉就没法把 flush 失败送进驱逐路径；只支持旧 `http.Flusher` 的 writer 自动包一层转发，兼容不回升。两个 flush 形态都不支持的 `ResponseWriter` 原样传入，go-sse 照旧用 500（`Server-sent events unsupported`）拒掉，维持原有行为。`SetWriteDeadline` 对不支持的 writer（如 `httptest.ResponseRecorder`）是软的，旧行为照旧，现有测试一行不改全过。传输面上钉了边界：`pkg/web` 提供的是普通 HTTP/1.1，HTTP/2 不在这次改动范围内（PR 原文）。整处改动是 `server.go` +87/-12——减少的是两个构造器字段列的对齐与 `ServeHTTP` 换参一行；测试 +215 行。

## 被摘的客户端自己回来

浏览器 `EventSource` 断线自动重连（dashboard 的 app.js 从 1 秒退避到 30 秒封顶）。新连接带着 `Last-Event-Id` 头，go-sse 的 `Upgrade` 读出来放进订阅，`Joe` 受理时先走重放：`FiniteReplayer`（ralphex 里配的窗口是 `DefaultReplayerSize` = 10000）从该 ID 之后的事件一条条补给新客户端。复现程序的 REPLAY 相：18 条已发（自动编号 0-17），新连接报 `Last-Event-Id: 1`，从 id 2 起补 16 条，第一条就是 id 2。

窗口是有限的：停读超过 10000 条事件的时间，被覆盖的旧半截补不回来。这是重放窗口本身的边界（新客户端拿到的本来也只是最近 10000 条），不是驱逐带进来的回归。

复现程序的四个相——冻住、反事实误杀、驱逐后继续、重放补发——在 `停读卡死_ralphex/sse_freeze_demo/`，`go run .`（约 20 秒）全过：PLAIN 相第 5 个事件的 `Publish` 不返回、堆栈停在 `Joe.start`；AFTER 相停读客户端 1 秒内被 drop，其后 10 × 32 KiB 在 2 ms 内发完。上游也把每相的守护锁进了测试：`TestServer_HandleEvents_SlowClientDoesNotBlockPublish` 用同一个配方——开真 socket、不读、连发 32 KiB 事件直到 `handleEvents` 返回——在父树上卡住的 `Publish` 触发 3 秒守护，改后停读客户端在写 deadline 被摘、后续 publish 照旧快。

下次我坐在一个同步广播的下游，先问的事是：有一个客户端停读会怎样；答案是"等"的库，驱逐边界得自己划。

上游：`umputun/ralphex`，[#487](https://github.com/umputun/ralphex/pull/487)，父提交 [abaf2af7](https://github.com/umputun/ralphex/commit/abaf2af797acceee1a05514fbfc9b2101672a6be)，合并提交 [76607e06](https://github.com/umputun/ralphex/commit/76607e06d619a45090df7600e8455e149f0aae1d)。

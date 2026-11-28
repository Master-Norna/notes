# sse freeze demo

复现 umputun/ralphex PR [#487](https://github.com/umputun/ralphex/pull/487)：
一个停止读取的 SSE 客户端把整个 run 冻住，以及写的 deadline 为什么必须每次刷新。

- `sseClientWriter` / `sseWriter` 逐字取自合并提交
  `76607e06` 的 `pkg/web/server.go:285-353`，唯一改动是超时做成参数
  （demo 用 1 秒，生产是 10 秒）。
- 配方照 PR：4 KiB 接收缓冲、发一次请求、一个字节不读——合盖、冻标签。

## 跑法

```sh
go run .        # 四个相，约 20 秒；首次运行从代理下载 go-sse v0.12.0
```

四相：PLAIN（父提交行为，`Publish` 不返回、堆栈停在 `Joe.start`）、
ONESHOT（反事实：deadline 不刷新，静默过的健康客户端被误杀）、
AFTER（修复行为：停读 1 秒内被摘，其后 10×32 KiB 约 2 ms 发完）、
REPLAY（带 `Last-Event-Id` 重连，从 id 2 起补发缺口）。

取证记录在 `.yan/ralphex-sse-freeze/`；`LICENSE` 为上游 MIT（逐字）。

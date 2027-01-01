# vLLM 在四卡 2080Ti 上跑 27B：TP4 单路比 TP2 慢一半，8 路并发才把卡用起来

同一台机器、同一个模型、同样用 int8 KV，四张 RTX 2080 Ti 22 GB 改装卡按 TP4 铺开，单路解码只有两卡 TP2 的一半：14–21 tok/s 对 33–36 tok/s。

四张卡的价值不在单路，在并发。换到 fp16 KV、关掉投机解码、开 8 路，总吞吐 168.6 tok/s，是四卡单路的 7.2 倍。

这不是调出来的。五种搭配一档一档试下来，剩下的是最后这一档，表里是结果，后面按试的顺序写。

| 搭配 | 上下文 | 短上下文 | 90K 解码 | 8 路合计 | KV 池（token） |
|---|---|---|---|---|---|
| 两卡 TP2 + int8 KV | 128K | 33–36 tok/s | 2.3 | — | 18.1 万 |
| 四卡 TP4 + int8 KV | 256K | 14–21 | 1.0 | — | 119 万 |
| 四卡 TP4 + fp16 KV + MTP3 | 256K | 17.6 | 17.6 | 96.8 | 63.4 万 |
| 四卡 TP4 + fp16 KV，关 MTP | 256K | 23.5 | 23.5 | 168.6 | 69.4 万 |
| PP2×TP2 | 256K | — | — | 17.8（4 路） | — |

同一台机器、同一个 Qwen3.8-27B-FP8，vLLM 0.1.17 的 SM 7.5 分支，2026-11-19 采集。表里的「短上下文」指 4K 以内。

模型是稠密 27B，不是 MoE，FP8 权重（e4m3，128×128 分块）一共 29 GB。按 TP4 摊，每卡 7.45 GB，剩下的全归 KV；按 TP2 摊，每卡 14.5 GB，44 GB 总显存里留给 KV 的不到 7.5 GB。原生上下文 262144，没开 YaRN 外推。

卡是四张改装到 22 GB 的 2080 Ti（TU102，算力 [SM 7.5](https://developer.nvidia.com/cuda-gpus)），插在一块双路 X99 板上：双路 Xeon E5-2698 v4（40 核 80 线程）、125 GiB 内存、Ubuntu 22.04.5。

## 先把四张卡的连线看清楚

```
        GPU0    GPU1    GPU2    GPU3    CPU Affinity   NUMA
GPU0     X      PHB     SYS     SYS     0-19,40-59      0
GPU1    PHB      X      SYS     SYS     0-19,40-59      0
GPU2    SYS     SYS      X      PHB     20-39,60-79     1
GPU3    SYS     SYS     PHB      X      20-39,60-79     1
```

两两成组：GPU0、GPU1 挂在 CPU0 的 PCIe 根下，GPU2、GPU3 挂在 CPU1 下。组内是 [PHB](https://docs.nvidia.com/deploy/nvidia-smi/index.html)，同一个根桥；跨组是 SYS，要过 QPI，落到对方 NUMA 节点的内存上再回来。

`nvidia-smi topo -p2p` 全为 CNS：四张卡之间没有一条显存直通路，也没有 NVLink。GPU2 还只跑在 Gen3 x8 上，另外三张是 x16。

![四张卡的连线：两两成组，组内 PHB，跨组 SYS，没有 P2P](assets/fig1_topo.png)

这张表已经把后面的一半结果写死了。TP2 走 GPU0 和 GPU1，每层的 allreduce 留在组内；TP4 每层都要跨一次 QPI，落到对面 NUMA 的内存上再回来。vLLM 的 [custom allreduce](https://github.com/vllm-project/vllm) 在超过两张 PCIe 卡、又没有 P2P 时自动禁用，只剩 [NCCL](https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/index.html) 走内存。四张卡不是把两张卡的通信成本翻一倍，是换了一条慢得多的路。

GPU2 还兼着最差的散热：83 ℃、风扇 80%，长跑时它是最先降频的那张。

## 两卡 TP2：单路最快的一档，只开到 128K

最开始是两张卡，KV 用 int8，池子 18.1 万 token，131072 的 1.38 倍。

短上下文 33–36 tok/s，是这台机器上单路跑得最快的时候。上下文拉到 90K，掉到 2.3 tok/s。四卡那档在同一个位置掉到 1.0，两条线都塌，原因在下面那张图里。

## 四卡 TP4 + int8 KV：显存够了，长文塌到 1 tok/s

把四张卡都用上，权重摊到每卡 7.45 GB，int8 KV 的池子做到 119 万 token，是 262144 的 4.5 倍。

短上下文先掉了：14–21 tok/s，正好是两卡的一半。跨 QPI 的 allreduce 每层都要付一次，付在每一个 token 上。

90K 上下文时是 1.0 tok/s。

![KV 精度与上下文长度：fp16 两条是平的，int8 两条都塌](assets/fig2_kv_decode.png)

图上有两组线，形状完全不同。fp16 的两条是平的（23.5 与 17.6），每 token 43 ms，上下文拉到 90K 也不变；int8 的两条都塌：两卡 2.3，四卡 1.0。塌不塌跟几张卡没关系，只跟上下文多长有关系。

每生成一个 token，都要把整段 KV 从显存里读一遍。int8 把这段读的字节数减半，代价是每个元素多一道反量化，而这道工序的工作量跟着上下文长度一起涨。四张卡多出来的显存，最后换来一段跑不动的长文。

## fp16 KV 加投机解码：开了比关着慢四分之一

换成 fp16，顺手把 MTP 一起打开：主模型后面挂三个 MTP 头，每步先猜三个 token，再并行验证。KV 池 63.4 万 token，够 2.4 个满长度的会话；上一档掉到 1 tok/s 的那种长文，这里跑得动。

服务器日志里，每步被接受的草稿 token 是 1.22 个，不开投机解码时每步出 1 个。可实测单路 17.6 tok/s，比不开 MTP 的 23.5 低四分之一——开了反而慢。三个头每步都要多做一次前向、一次同步，还占掉 6 万 token 的 KV，这些开销比省下的步数贵。8 路并发时差距拉得更开：开着 MTP 是 96.8，关掉是 168.6，两次启动只差这一个开关。

这一档已经永久关闭。

## PP2×TP2：四路并发只有 17.8

还有一个想法：四张卡分两组，组内 TP=2、组间 PP=2。这样每层的 allreduce 都留在组内，跨组的只剩层间激活，量小得多。

实测 4 路并发 17.8 tok/s，每路 4.45。

PP 的两级都得有活干才不空转。4 路时第一级算完等第二级、第二级算完等第一级，两边轮流空着，省下的通信被空泡吃回去。8 路也许填得满，可那时 TP4 已经到 168.6，没有理由回头再试。

## 现在这一档：fp16 KV、关 MTP、8 路并发

留下的启动参数，只挑与上面几档有关的几行：

```text
--tensor-parallel-size 4 --pipeline-parallel-size 1
--dtype half --quantization fp8
--max-model-len 262144
--max-num-seqs 8 --max-num-batched-tokens 3200
--kv-cache-dtype auto            # 落在 fp16
--enable-chunked-prefill --enable-prefix-caching
--async-scheduling
--gpu-memory-utilization 0.92
```

每卡占用 20,473 MiB / 22,528 MiB，KV 池 694,181 token，是 262144 的 2.65 倍；8 路并发时每路平均分到 86,800 token。

| 指标 | 数值 |
|---|---|
| 单路生成 | 22–25 tok/s（日志 22.3 / 23.9 / 24.5） |
| 8 路合计 | 165–170 tok/s |
| 预填充 | 5400–7000 tok/s |
| 每 token 解码 | 约 43 ms，恒定 |
| Prefix 缓存命中 | 94%（长会话） |
| 67K 长文检索 | 33.5 s 答对埋点 |
| 冷启动 | 3–5 分钟（引擎初始化 115 s，其中 CUDA Graph 编译 90 s） |

网关外面还有一道闸：活跃 8 路、最多 2 路排队，第 11 路直接拒。这个上限写死在网关代码里，宁可让新请求立刻拿到 429，也不让队伍排到首字延迟没边。

这一档不是每一列都最好。短上下文 23.5 比两卡档的 33–36 慢，冷启动 3–5 分钟也不能算快。它赢在 256K 和并发：8 路 168.6，是单路的 7.2 倍。

如果需求只是短问答，两卡档更划算，单路快四成、冷启动也短。选这一档，是因为这台机器的用途是长上下文。

## 这些数是怎么读出来的

上面那些数来自两个地方：启动日志和 `nvidia-smi`。

KV 池的容量在启动日志里，引擎初始化完会报一次总数，69.4 万就是从那儿来的。每秒多少 token 是运行日志里按请求统计的，量单路读一条请求，量 8 路就同时发 8 条。43 ms 不用单独量，23.5 取个倒数。

拓扑与占用归 `nvidia-smi`：

```text
nvidia-smi topo -m                 # 两两之间是 PHB 还是 SYS
nvidia-smi topo -p2p               # 有没有显存直通路，全 CNS 就是没有
nvidia-smi dmon -s pucvmet -c 5    # 五秒一行的利用率、温度、显存
```

死锁那次一眼就能判：`nvidia-smi` 里利用率停在 0，vLLM 日志里 `Running: 1` 挂着一个，客户端一个字节都收不到。三样同时成立就是它。

## `safe` 改 `auto`，快 21%

SM 7.5 的补丁路径自己带一个开关：

```text
VLLM_SM75_SPEC_SYNC_MODE=auto
```

启动脚本里原来写死的是 `safe`，等于每步多一次全流同步。改成 `auto` 之后，同样的 8 路负载快 21%。

它是这个分支为了在没有 FP8 硬件的卡上跑通而加的，上游没有这个参数。换分支或升级时，第一件要核的就是它有没有被改回去。

## 一个会死锁的预填调度器

分支里还带了一个 `qwen_sched.ExclusivePrefillScheduler`，是给 int8 KV 的快速预填写的：让预填独占一轮，别和解码抢。

fp16 KV + 8 路并发下，它会把队列藏死。症状是三样同时出现：`nvidia-smi` 里 GPU 0%、vLLM 日志里 `Running: 1`、客户端收不到任何字节。GPU 空转，引擎说有一个请求在跑，请求方挂着等，谁也不动。

拿掉它、换回原生调度器之后，同样的负载正常跑完。预填与解码的取舍交给 `--max-num-batched-tokens`（现在 3200）和 [chunked prefill](https://docs.vllm.ai/en/latest/configuration/optimization/) 去做。

## 换一台机器，第一件要量的是 P2P

这五种搭配的顺序，事后看是反的。

换成我重来一遍，`nvidia-smi topo -p2p` 摆在最前面。有 NVLink 或者有 P2P 的机器，四卡 TP4 是加法；这块 X99 板上，超过两张卡之后每一层 allreduce 都要过 QPI，TP4 单路必然比 TP2 慢，用不着试到最后才知道。

接着要看这台机器打算吃多长的上下文。int8 KV 在显存不够的时候像唯一的出路，可它换来的是 90K 时 1 tok/s——上下文一长，先怀疑 KV，再怀疑别的。

投机解码排在 KV 后面，先量接受率。实测开着比关着慢四分之一，那三个头的显存不值得付。

PP 留在最后。它要的是并发，不是卡数。

机器与数据：双路 Xeon E5-2698 v4、125 GiB 内存、4×RTX 2080 Ti 22 GB（改装）、Ubuntu 22.04.5、驱动 580.178.04、PyTorch 2.11.0+cu128、vLLM 0.1.17（`vLLM-2080Ti-Definitive` 分支）。采集时间 2026-11-19。

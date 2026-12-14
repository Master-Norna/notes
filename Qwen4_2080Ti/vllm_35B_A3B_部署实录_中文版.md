# 在四张 2080Ti 上用 vLLM 跑 Qwen4-35B-A3B：关掉投机解码掉到 80 tok/s，1M 上下文反而多装 KV

四张 RTX 2080 Ti 22 GB，一个总参 56.8G 的 MoE。`--max-model-len` 从 200000 提到 1000000，KV 池从 151 万 token 涨到 208 万；投机解码从开到关，短上下文解码从 306 tok/s 掉到 80。这台机器上，批与显存比例这两个看着该往大调的参数，调大都是亏的。换代那笔账——上一代稠密 27B 与这一档的 13 倍里模型和投机各占多少——在[《同一台四卡 2080Ti，从稠密 27B 换到 MoE 35B-A3B》](../代际对照_2080Ti/vllm_27B_对_35B_A3B_中文版.md)里另算。

| 项 | 值 |
| --- | --- |
| 模型 | `Qwen4-35B-A3B-FP8`，总参 56.8G，每 token 从 256 个专家里激活 8 个 |
| 权重 | FP8（128×128 分块），57 GB / 33 个分片，TP4 后每卡 10.57 GiB |
| 拓扑 | TP4 + DCP2（解码上下文并行） |
| 上下文 | `--max-model-len 1000000` |
| 并发 | `--max-num-seqs 4` |
| KV | fp8，池 2,076,763 token |
| 显存 | 每卡 19.7 / 22 GiB：权重 10.57 + KV 8.29 + 其余约 0.8 |
| 投机解码 | dflash2，草稿 7 个 token |
| 冷启动 | 155–160 秒 |

模型 40 层：30 层 GDN（门控线性注意力）加 10 层全注意力，隐藏层 2048，位置编码上限 1,048,576。56.8G 参数里有 20.5G 是 n-gram 嵌入表，用 `--engram-config cpu_offload:true` 常驻系统内存，语言模型本体 36.3G。显存之外还挂着一笔内存账：这张表常驻系统内存，而这台机器没有配置 swap——内存和显存一样，是硬上限。

## 早先那个 1111 tok/s 是错的

先说测速，下面所有数都立在这次更正上。

最初报的是 4K 上下文解码 1111 tok/s、3 路合计 1164。重测之后是 125–164。流式响应里推出来的是一个一个 SSE 块，块和 token 不是一回事，以重测为准。

重测的做法是三件事。`temperature=0` 保证可复现；`ignore_eos` 强制定长，免得短回答把分母搅乱；跑两种输出长度，用两次的总用时求斜率——斜率的倒数是每 token 时间，截距里含着预填与固定开销，一并扣掉。

| 输入 | 预填 | 单路解码 |
| --- | ---: | ---: |
| 短上下文 | — | 306 tok/s |
| 4K | 2200 tok/s | 125–164 tok/s |
| 32K | 2830 tok/s | 203 tok/s |
| 128K | 2970 tok/s | 176 tok/s |
| 256K | 2920 tok/s | 82 tok/s |

4K 到 128K 之间在 125–203 之间起伏，看不出单调趋势；真正掉下来的是 256K 的 82。预填那一列几乎不动，2200 到 2970。

![预填速率与解码速率随上下文长度的变化：预填几乎持平，解码在 256K 掉到 82](assets/fig1_context_speed.png)

规划按 200 tok/s 解码、2800 tok/s 预填估：4K 输出约 20 秒，40 万 token 输入光预填就要 140 秒。

## 四条硬约束

这四条都是撞出来的，不是推出来的，再试一遍还是同样的结果。

**TP 只能 4。** 设成 2 的时候单卡权重就要 19.63 GiB，21.31 / 21.48 GiB 之后连 144 MiB 都拿不出来，直接 OOM。四张卡必须合成一套，没有「一半跑一个副本」的分法。

**KV 只能 fp8。** 稀疏注意力的索引器只接受 BF16、FP8-E4M3 与 NVFP4 三种主 KV，换别的起不来：

```text
NotImplementedError: Qwen4Exp QSA requires BF16, FP8 E4M3 or NVFP4 main KV
```

2080 Ti 是 Turing，SM 7.5，没有 BF16 硬件单元，名单里剩下的只有 fp8。fp16 不在名单上，换上去就是上面那行报错，不是慢一点。

**投机 token 只能 7。** 框架源码里写死 `num_speculative_tokens <= 7`，填 12 或 16 会被拒：

```text
Qwen4Exp speculative decoding requires ...
```

**索引器只能 auto。** `deep_select` 限 SM100a / SM103a（Blackwell 那一代），在 2080 Ti 上自动降级到 `per_row`。

## 投机解码是命根子

关掉它，解码从 125–306 掉到 79–80 tok/s。12-14 专门做过一次 A/B：`SPEC=0` 跑出来 80 与 79，恢复之后是 306 与 125。

机制不在「猜得准」，在「摊薄」。MoE 解码每一步只激活 8 个专家，算力用不满，瓶颈是把权重从显存里读一遍；既然这一遍非读不可，那就让这一遍多产出几个 token。草稿模型一次给 7 个候选，主模型把它们放进同一次批量验证里，权重只读一遍。

实测平均接受长度 5.3 / 7，草案接受率 62%。也就是说不是一步赚 7 个，是赚 5.3 个——但这 5.3 个共用同一遍权重读取。

![投机解码的一步：关掉时读一遍权重出一个 token，开着时同一遍读出平均 5.3 个](assets/fig2_spec_step.png)

## 上下文设 1M，比 200K 多装 KV

这一条最反直觉：`--max-model-len` 从 200000 提到 1000000，KV 池从 151 万 token 涨到 208 万，速度基本不变。

GDN 线性注意力的状态页是按块计费的，块的大小跟着 `max-model-len` 走：200K 时是 1152，1M 时是 2304。块大小翻倍，块数减半，每块那份固定开销也就少付一半，省下来的全进了 token。

200K 在这台机器上是纯亏配置：上下文只有 1M 的五分之一，KV 池也从 208 万缩到 151 万。

## 1M 是标称，40 万是规划

386K token 输入要 160 秒预填；77 万 token 跑了 20 分钟还没完。10 层全注意力的成本随长度平方增长，1M 是接口上限，不是工作上限。

埋针召回（把档案编号原样复述出来）五档全中：

| 上下文 | 埋针深度 | 结果 |
| --- | --- | --- |
| 7,762 token | 50% | 命中 |
| 30,939 token | 50% | 命中 |
| 123,763 token | 5% | 命中 |
| 123,647 token | 95% | 命中 |
| 386,303 token | 50% | 命中 |

## 批调大 4 倍，KV 池掉到 79 万

`--max-num-batched-tokens` 从 4096 提到 16384，KV 池从 208 万 token 掉到 79 万，速度没有因此变快。保持 4096。

调大它，每一步多占的显存是从 KV 池里出的，而预填并没有因此变快。

## 显存比例 0.94 提到 0.97，白调

多给出 0.65 GiB，听起来该多装些 token。实际 KV 池的 token 数一模一样，都是 2,076,763——多出来的那点被块取整吃掉了。保持 0.94，留出的余量给图捕获与碎片更划算。

## 并发能涨吞吐，不是线性

各跑 512 token 输出的一组：

| 并发 | 合计 | 单路 |
| --- | ---: | ---: |
| 1 路 | 119 tok/s | 119 |
| 2 路 | 192 tok/s | 96 |
| 4 路 | 315 tok/s | 79 |

4 路是 1 路的 2.6 倍，不是 4 倍；单路从 119 降到 79。所以 `--max-num-seqs` 是「多服务几个人」与「单人跑多快」之间的旋钮，不是纯吞吐开关。

这一组的 119 与上面斜率表的 306 不是同一个口径：斜率表扣掉了预填与固定开销，这一组是整段请求的平均值。两个数各自成立，不能相减。

4 路 × 40 万 = 160 万，刚好落在 208 万的池子里。再往上调并发，每路分到的上下文就要往下让。

显存是启动时一次预分配的，运行期不再向驱动申请；真超出 KV 池也不会崩，触发的是抢占重算和排队——耗时变长，服务还在。

## DCP2 而不是 DCP1

DCP1 在短中上下文快 5–8%，省掉跨 rank 的 KV 通信；代价是 KV 池少 31–50%。这台机器的目标是 40 万以上的上下文，绑死的是 KV 而不是延迟，所以选 DCP2。

## 推理模型：`max_tokens` 给小了会拿到空正文

这是推理模型，思考过程先占预算。一句「什么是 KV 缓存」在 `max_tokens=256` 下正文是 `null`、`finish_reason=length`，completion 用满 256；给到 1024 才正常，228 token、`finish_reason=stop`。

判断有没有真的在思考，看 `message.reasoning` 字段——不是 `reasoning_content`。正文为空时先看它有没有在烧 token，就知道是模型没答还是预算没了。给多少：默认 512 起步，正式任务给到 1024–4096。

之前一批召回测试报了 5 个「失败」，回头一看全是 `max_tokens=64` 截断出来的假失败。

默认思考档是 `xhigh`，一句「hi」也能烧掉 200 多 token。要快有两条路：请求里给 `reasoning_effort`（`low` / `high` / `xhigh`），或者 `chat_template_kwargs` 里 `enable_thinking: false` 整个关掉。

有一处要单独记：图片配多问句时，`xhigh` 会打转。同一张图问「四项分别是什么」，两次都陷在思考里，3000 token 烧光、正文为空；换成 `low` 或者关掉思考，7 到 16 秒正确答完。纯文字的多问句不会这样，照样烧预算，但出正文。看图配多问时降档。

思考档的合法值也要对齐：`high` 会被映射到 `xhigh`，`medium` 映射到 `low`（上游模板没有 medium 这一档），`off` 等同关掉思考。还有一处：服务端原来无条件注入 `reasoning_effort=xhigh`，客户端传 `enable_thinking: false` 会直接报 conflict。

## 沙箱：chroot 不行，bwrap 要补两样

服务跑在 rootfs 沙箱里。用户命名空间里 `mount --bind /dev` 被内核挡死（devtmpfs 不属于当前 userns，`--make-rprivate` 也救不了），所以 chroot 走不通，只能用 [bwrap](https://github.com/containers/bubblewrap)。

用 bwrap 之后有两处要补：

```bash
--ro-bind /etc/resolv.conf /etc/hosts /etc/nsswitch.conf /etc/gai.conf
--ro-bind /etc/ssl/certs /etc/ca-certificates
```

不补 resolv.conf，沙箱里没有解析器，多模态请求传 http 图片链接会报 `Temporary failure in name resolution`（base64 不受影响）；https 的图片地址还需要 CA 证书。

反过来，`/etc/localtime` 别绑：它是指向 rootfs 里不存在路径的软链，bwrap 会直接起不来。

还要设 `TRITON_LIBCUDA_PATH`，否则 Triton 的 `driver.py` 跑 `ldconfig -p` 找不到 `libcuda.so`，报 `libcuda.so cannot found!`。

清理残留时也有一条：`kill -9` 掉 bwrap 杀不掉沙箱里 PID 1 的 python，显存会一直被占着。按 `nvidia-smi` 报的 PID 核过属主再杀。

## 图片也按 token 计费

视觉塔是权重里自带的：27 层，隐藏层 1152，patch 16，权重里带 333 个 `model.visual.` 前缀的张量，不是另挂的适配器。请求格式就是 OpenAI 的 `image_url`；启动参数 `--limit-mm-per-prompt {"image":64,"video":0,"audio":0}` 把单请求封在 64 张图，视频与音频没开。

图像 token 大致按每 32×32 像素一个收：宽高都是 32 的倍数时正好是（宽/32）×（高/32），不是时接近这个值。实测：

| 尺寸 | 图像 token | 尺寸 | 图像 token |
| --- | ---: | --- | ---: |
| 480×320 | 150 | 1280×800 | 1000 |
| 640×400 | 240 | 1920×1080 | 2040 |
| 960×1280 | 1200 | 2560×1440 | 3600 |

三张 480×320 同发合计 450 token，多图没有问题。要看一张图占掉多少上下文，读 `usage.prompt_tokens_details.multimodal_tokens.image`：多模态请求里它如实回报，纯文本请求该项为 null。判断一条请求走没走视觉通路，看它，比看正文是否为空可靠。

实测效果：中文表格 OCR（4 列×4 行、带红色备注）全对，还指出表中正文与备注互相矛盾；960×1280 生成图的细节——杯子压在红本上、翻页钟显示 3:15、右下角的「AI 生成」水印——都认了出来；三张图同发时顺序与标签全对。

## 工具调用要显式开

推理侧没开工具解析时，带 `tools` 或 `tool_choice:"auto"` 的请求会被直接 400 拒掉：

```text
"auto" tool choice requires --enable-auto-tool-choice and --tool-call-parser to be set
```

启动参数里加 `--enable-auto-tool-choice --tool-call-parser qwen4` 就好，`qwen4` 是 vLLM 自带的工具解析器之一。实测带工具的请求正确返回 `finish_reason=tool_calls` 与参数（一次 `get_weather` 调用），`tool_choice:"none"` 时照常文本回答、忽略工具。

## 一句判据

这台机器上每个「往大调一点」的冲动，先问它从哪块显存里出：出在 KV 上，是拿上下文换速度；出在每块的固定开销上，是白丢。1M 上下文、4096 批、0.94 比例这三个数，都是这么定下来的。

机器与数据：双路 Xeon E5-2698 v4、125 GiB 内存、4×RTX 2080 Ti 22 GB（改装）、PCIe 3.0 无 NVLink、Ubuntu 22.04.5、驱动 580.178.04、vLLM 0.1.17（`vLLM-2080Ti-Definitive` 分支，rootfs v0.3.5-post4）。采集时间 2026-12-14。
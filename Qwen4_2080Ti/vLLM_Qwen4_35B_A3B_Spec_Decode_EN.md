# Qwen4-35B-A3B on vLLM with four 2080 Ti cards: speculative decoding off drops decode to 80 tok/s; a 1M context holds more KV than 200K

Four RTX 2080 Ti 22 GB cards, one MoE with 56.8G total parameters. Raise `--max-model-len` from 200000 to 1000000 and the KV pool grows from 1.51M tokens to 2.08M; turn speculative decoding off and short-context decode falls from 306 tok/s to 80. On this machine, the two parameters that look like they should be turned up — batch and the memory fraction — are both losses when raised. The generational ledger — of the 13× between the previous-generation dense 27B and this tier, how much belongs to the model and how much to speculation — is worked out in [Same four 2080 Ti cards, from dense 27B to MoE 35B-A3B](../代际对照_2080Ti/vLLM_27B_to_35B_A3B_GEN_EN.md).

| Item | Value |
| --- | --- |
| Model | `Qwen4-35B-A3B-FP8`, 56.8G total parameters, 8 of 256 experts active per token |
| Weights | FP8 (128×128 blocks), 57 GB / 33 shards, 10.57 GiB per card after TP4 |
| Topology | TP4 + DCP2 (decode context parallel) |
| Context | `--max-model-len 1000000` |
| Concurrency | `--max-num-seqs 4` |
| KV | fp8, pool of 2,076,763 tokens |
| Memory | 19.7 / 22 GiB per card: weights 10.57 + KV 8.29 + about 0.8 for the rest |
| Speculative decoding | dflash2, 7 draft tokens |
| Cold start | 155–160 seconds |

The model has 40 layers: 30 GDN (gated linear attention) plus 10 full-attention layers, hidden size 2048, position-encoding ceiling 1,048,576. Of the 56.8G parameters, 20.5G is the n-gram embedding table, kept resident in system memory with `--engram-config cpu_offload:true`; the language-model body is 36.3G. Beyond VRAM there is a second ledger: that table sits in system RAM, and this machine has no swap configured — RAM, like VRAM, is a hard ceiling.

## The earlier 1111 tok/s was wrong

Start with the speed measurements: every number below rests on this correction.

The original report said 1111 tok/s of decode at 4K context, and 1164 across three streams in total. The re-measurement says 125–164. A streaming response is pushed out as SSE chunks one by one, and a chunk is not a token; the re-measurement is the number to trust.

The re-measurement comes down to three things. `temperature=0` for reproducibility; `ignore_eos` to force a fixed length so short answers do not skew the denominator; and two output lengths, with the slope taken from the two runs' total times — the reciprocal of the slope is time per token, and the intercept holds prefill and fixed overhead, subtracted out along with it.

| Input | Prefill | Single-stream decode |
| --- | ---: | ---: |
| Short context | — | 306 tok/s |
| 4K | 2200 tok/s | 125–164 tok/s |
| 32K | 2830 tok/s | 203 tok/s |
| 128K | 2970 tok/s | 176 tok/s |
| 256K | 2920 tok/s | 82 tok/s |

Between 4K and 128K the numbers wander between 125 and 203 with no monotonic trend; the real drop is the 82 at 256K. The prefill column barely moves, from 2200 to 2970.

![Prefill and decode speed against context length: prefill stays nearly flat, decode drops to 82 at 256K](assets/fig1_context_speed.png)

Planning uses 200 tok/s decode and 2800 tok/s prefill: a 4K output takes about 20 seconds, and a 400K-token input needs 140 seconds of prefill alone.

## Four hard constraints

All four were hit, not derived; run them again and the results are the same.

**TP has to be 4.** At TP2 the weights alone take 19.63 GiB on a single card, and past 21.31 / 21.48 GiB even 144 MiB cannot be found — straight OOM. The four cards must form one set; there is no "run a replica on each half" split.

**KV has to be fp8.** The sparse-attention indexer accepts only three main KV types — BF16, FP8-E4M3 and NVFP4 — and anything else fails to start:

```text
NotImplementedError: Qwen4Exp QSA requires BF16, FP8 E4M3 or NVFP4 main KV
```

The 2080 Ti is Turing, SM 7.5, with no BF16 hardware units, which leaves only fp8 on that list. fp16 is not on it either; switching to fp16 gives the error above, not just a little slowness.

**Speculative tokens have to be 7.** The framework source hard-codes `num_speculative_tokens <= 7`; 12 or 16 is rejected:

```text
Qwen4Exp speculative decoding requires ...
```

**The indexer has to stay on auto.** `deep_select` is limited to SM100a / SM103a (the Blackwell generation); on the 2080 Ti it falls back to `per_row` on its own.

## Speculative decoding is the lifeline

Turn it off and decode drops from 125–306 to 79–80 tok/s. A dedicated A/B on 12-14: `SPEC=0` gave 80 and 79; after restoring it, 306 and 125.

The mechanism is not "guessing right" but "amortizing". Each MoE decode step activates only 8 experts, so compute is never saturated and the bottleneck is reading the weights from memory once. Since that read has to happen anyway, make it produce more tokens: the draft model offers 7 candidates at once, and the main model verifies them in one batched pass — the weights are read once.

Measured average accepted length is 5.3 of 7, with a 62% draft acceptance rate. So it is not 7 tokens per step but 5.3 — and those 5.3 share a single weight read.

![One speculative-decoding step: with it off, one weight read produces one token; with it on, the same read produces 5.3 on average](assets/fig2_spec_step.png)

## A 1M context holds more KV than 200K

This is the most counterintuitive one: raising `--max-model-len` from 200000 to 1000000 grows the KV pool from 1.51M tokens to 2.08M, with speed essentially unchanged.

GDN linear-attention state pages are billed per block, and the block size follows `max-model-len`: 1152 at 200K, 2304 at 1M. Double the block size, halve the block count, and each block's fixed overhead is paid half as many times — everything saved goes into tokens.

On this machine, 200K is a pure loss: one-fifth of the 1M context, and the KV pool shrinks from 2.08M to 1.51M.

## 1M is nominal, 400K is for planning

A 386K-token input takes 160 seconds to prefill; 770K tokens ran for 20 minutes and was still not done. The cost of the 10 full-attention layers grows with the square of the length. 1M is the interface ceiling, not the working ceiling.

Needle recall — reciting the archive number verbatim — hit all five tiers:

| Context | Needle depth | Result |
| --- | --- | --- |
| 7,762 tokens | 50% | Hit |
| 30,939 tokens | 50% | Hit |
| 123,763 tokens | 5% | Hit |
| 123,647 tokens | 95% | Hit |
| 386,303 tokens | 50% | Hit |

## A 4× batch cut the KV pool to 790K

Raising `--max-num-batched-tokens` from 4096 to 16384 drops the KV pool from 2.08M tokens to 790K, with no speed gain. Keep it at 4096.

Raising it means the extra per-step memory comes out of the KV pool, and prefill does not get faster for it.

## Memory fraction 0.94 to 0.97 buys nothing

Handing out an extra 0.65 GiB sounds like more tokens. The KV pool ends up with exactly the same token count, 2,076,763 — the little extra is eaten by block rounding. Keep 0.94; the headroom left for graph capture and fragmentation is worth more.

## Concurrency raises throughput, not linearly

Each run in this group produces 512 tokens of output:

| Concurrency | Total | Per stream |
| --- | ---: | ---: |
| 1 stream | 119 tok/s | 119 |
| 2 streams | 192 tok/s | 96 |
| 4 streams | 315 tok/s | 79 |

Four streams are 2.6× of one stream, not 4×; the single stream falls from 119 to 79. So `--max-num-seqs` is the knob between "serving more people" and "how fast one person runs", not a pure throughput switch.

The 119 in this group and the 306 in the slope table are not the same measurement: the slope table subtracts prefill and fixed overhead, while this group is the average over the whole request. Each number stands on its own; they cannot be subtracted from each other.

Four streams × 400K = 1.6M, which just fits inside the 2.08M pool. Raise concurrency further and every stream has to give context back.

Memory is preallocated once at startup; nothing more is requested from the driver at runtime. Even truly exceeding the KV pool does not crash — what fires is preemption with recompute and queueing: latency grows, service stays up.

## DCP2, not DCP1

DCP1 is 5–8% faster at short-to-medium context and saves the cross-rank KV communication; the cost is a KV pool 31–50% smaller. This machine targets 400K+ context and is bound by KV, not latency, so the choice is DCP2.

## Reasoning model: a too-small `max_tokens` returns an empty body

This is a reasoning model: the thinking process takes budget first. Asking "what is a KV cache" at `max_tokens=256` returns a `null` body with `finish_reason=length`, the completion spending all 256 tokens; at 1024 it behaves — 228 tokens, `finish_reason=stop`.

To tell whether it is really thinking, read the `message.reasoning` field — not `reasoning_content`. When the body is empty, check first whether it is burning tokens; that tells you whether the model failed to answer or the budget ran out. How much to give: start at 512 by default, 1024–4096 for real tasks.

An earlier batch of recall tests reported 5 "failures"; on review they were all false failures from `max_tokens=64` truncation.

The default thinking tier is `xhigh`; even a single "hi" burns more than 200 tokens. Two ways to go faster: pass `reasoning_effort` (`low` / `high` / `xhigh`) in the request, or turn thinking off entirely with `enable_thinking: false` in `chat_template_kwargs`.

One thing to note separately: with images plus multiple questions, `xhigh` spins. Asking one image "what are the four items" left it stuck in thinking both times — 3000 tokens burned, empty body; on `low`, or with thinking off, it answers correctly in 7 to 16 seconds. Text-only multi-questions do not do this: they still burn budget but still produce a body. When pairing images with multi-questions, drop the tier.

The legal thinking-tier values need aligning too: `high` is mapped to `xhigh`, `medium` to `low` (the upstream template has no medium tier), and `off` is the same as turning thinking off. One more: the server used to inject `reasoning_effort=xhigh` unconditionally, so a client sending `enable_thinking: false` got a conflict error outright.

## Sandbox: chroot does not work; bwrap needs two additions

The service runs inside a rootfs sandbox. Inside a user namespace the kernel blocks `mount --bind /dev` outright (devtmpfs does not belong to the current userns, and `--make-rprivate` does not save it), so chroot is a dead end; only [bwrap](https://github.com/containers/bubblewrap) works.

With bwrap, two things have to be added:

```bash
--ro-bind /etc/resolv.conf /etc/hosts /etc/nsswitch.conf /etc/gai.conf
--ro-bind /etc/ssl/certs /etc/ca-certificates
```

Without resolv.conf the sandbox has no resolver: multimodal requests carrying http image links fail with `Temporary failure in name resolution` (base64 is unaffected); https image addresses also need the CA certificates.

Conversely, do not bind `/etc/localtime`: it is a symlink to a path that does not exist inside the rootfs, and bwrap refuses to start.

Also set `TRITON_LIBCUDA_PATH`, or Triton's `driver.py` runs `ldconfig -p`, cannot find `libcuda.so`, and reports `libcuda.so cannot found!`.

One more rule when cleaning up leftovers: `kill -9` on bwrap does not kill the PID-1 python inside the sandbox, and VRAM stays occupied. Check the owner against the PID `nvidia-smi` reports before killing.

## Images are billed per token too

The vision tower ships inside the weights: 27 layers, hidden size 1152, patch 16, with 333 `model.visual.`-prefixed tensors in the weights — not a separately attached adapter. The request format is OpenAI's `image_url`; the startup flag `--limit-mm-per-prompt {"image":64,"video":0,"audio":0}` caps a single request at 64 images; video and audio are not enabled.

Image tokens are billed roughly one per 32×32 pixels: when width and height are both multiples of 32 it is exactly (width/32) × (height/32); otherwise it comes out close to that. Measured:

| Size | Image tokens | Size | Image tokens |
| --- | ---: | --- | ---: |
| 480×320 | 150 | 1280×800 | 1000 |
| 640×400 | 240 | 1920×1080 | 2040 |
| 960×1280 | 1200 | 2560×1440 | 3600 |

Three 480×320 images sent together total 450 tokens; multiple images are fine. To see how much context one image takes, read `usage.prompt_tokens_details.multimodal_tokens.image`: it reports faithfully on multimodal requests and is null on text-only ones. To tell whether a request went through the vision path, check that — more reliable than checking whether the body is empty.

Measured results: Chinese-table OCR (4 columns × 4 rows, with red annotations) came out fully correct, and it even pointed out that the table's body text and annotations contradict each other; the details of a 960×1280 generated image — a cup resting on a red notebook, a flip clock showing 3:15, the "AI-generated" watermark in the lower-right corner — were all recognized; with three images sent together, order and labels were all correct.

## Tool calling has to be enabled explicitly

Without tool parsing enabled on the inference side, requests carrying `tools` or `tool_choice:"auto"` are rejected outright with 400:

```text
"auto" tool choice requires --enable-auto-tool-choice and --tool-call-parser to be set
```

Adding `--enable-auto-tool-choice --tool-call-parser qwen4` to the startup flags fixes it — `qwen4` is one of vLLM's built-in tool-call parsers. In testing, requests with tools returned `finish_reason=tool_calls` with correct arguments (one `get_weather` call), and with `tool_choice:"none"` it answered as plain text and ignored the tools.

## The criterion in one line

On this machine, every impulse to "turn it up a little" gets one question first: which part of memory does it come out of? Out of KV, and it trades context for speed; out of the fixed overhead per block, and it is simply lost. The three numbers — 1M context, 4096 batch, 0.94 memory fraction — were all settled this way.

Machine and data: dual Xeon E5-2698 v4, 125 GiB RAM, 4×RTX 2080 Ti 22 GB (modded), PCIe 3.0 without NVLink, Ubuntu 22.04.5, driver 580.178.04, vLLM 0.1.17 (`vLLM-2080Ti-Definitive` branch, rootfs v0.3.5-post4). Collected 2026-12-14.
# Same four 2080 Ti cards, same vLLM branch, dense 27B to MoE 35B-A3B: single stream 23.5 → 306 tok/s — only 3.4× of the 13× comes from the model

Same machine, same X99 board, four RTX 2080 Ti 22 GB cards, one vLLM branch. The previous generation was the dense Qwen3.8-27B-FP8, single-stream decode 23.5 tok/s; this generation is the MoE Qwen4-35B-A3B-FP8, single stream 306 tok/s at short context. The KV pool grew from 694K tokens to 2.08M, and the context limit from 262144 to 1000000.

The 13× sounds like free money. Turn speculative decoding off on both sides: the 27B is 23.5, the 35B-A3B is 80 — the model itself gives 3.4×, the rest is speculation. The two ledgers have to be kept separate, or the money spent on switching models gets miscounted.

| Item | Dense 27B (2026-11-19) | MoE 35B-A3B (2026-12-14) |
| --- | --- | --- |
| Architecture | Dense, 64 layers (48 linear + 16 full attention) | MoE, 40 layers (30 GDN + 10 full attention), 256 experts, 8 active |
| Weights | FP8, 29 GB, ~6.9 GiB per card | FP8, 57 GB, 10.57 GiB per card |
| Context | 262144 | 1000000, planned at 400K |
| KV | fp16, pool 694,181 tokens | fp8, pool 2,076,763 tokens |
| KV per token per card | 16 KiB | ~4.2 KiB |
| Concurrency | `--max-num-seqs 8` | `--max-num-seqs 4` |
| Single-stream decode | 23.5 tok/s | 306 tok/s (short context, with speculation) |
| Speculation off | 23.5 (MTP off = this tier) | 80 tok/s |
| Prefill | 5400–7000 tok/s | 2200–2970 tok/s |
| Concurrent total | 8 streams, 168.6 tok/s | 4 streams, 315 tok/s |
| Cold start | 3–5 min | 155–160 s |

The two tiers were not measured on the same day; a model swap sits between them. The full story of the 27B tier is in [vLLM on four 2080 Ti: TP4 halves single-stream speed, and eight streams are what pay for the cards](../并行搭配_2080Ti/vllm_Parallel_Setup_2080Ti_EN.md); the deployment details of this tier — hard constraints, speed-measurement corrections, the sandbox and thinking-mode pitfalls — are in [Qwen4-35B-A3B on vLLM with four 2080 Ti cards](../Qwen4_2080Ti/vLLM_Qwen4_35B_A3B_Spec_Decode_EN.md). This piece covers only what changed after the swap.

## The weights take a bigger cut, the KV pool still triples

![Memory ledger per 2080 Ti: the 27B is 6.9 GiB weights plus 10.6 GiB KV; the 35B-A3B is 10.6 GiB weights plus 8.3 GiB KV](assets/fig1_memory_ledger.png)

35B-A3B's weights are over 50% larger than the 27B's: 10.57 GiB per card against 6.9. By the usual expectation, KV should shrink with it. In fact KV does shrink, from 10.6 GiB to 8.3 GiB, yet the pool grows from 694K tokens to 2.08M — exactly 3×.

The difference is what each token costs. The 27B charges 16 KiB per token per card: 16 full-attention layers, each token per layer costing 2 (K/V) × 4 (KV heads) × 256 (head_dim) × 2 B (fp16) = 4 KiB, 16 layers is 64 KiB, split over four cards that is 16 KiB per card. The 35B-A3B charges about 4.2 KiB per token per card — 8.29 GiB divided by 2,076,763 is exactly that.

Two things combine into the difference: KV precision from fp16 to fp8 saves half, and full-attention layers from 16 down to 10 save nearly 40% more. On paper that is 3.2× cheaper per token; measured it is 3.8×. The remaining part has not been broken down item by item — the KV head count and head_dim fields have no measured data.

The ledger arithmetic was written up in [vLLM's `gpu-memory-utilization 0.92` is not 92%: a 20 GB ledger on a 2080 Ti](../显存账_2080Ti/vLLM_Memory_Accounting_2080Ti_EN.md); here only the numbers change: the 27B tier measured 20,473 MiB per card (weights ~6,914 + KV 10,847 + remainder 2,712), the 35B-A3B is about 20,170 MiB (weights ~10,820 + KV ~8,490 + remainder ~860). Both tiers run right against the ceiling, and the second is tighter — the remainder shrinks from 2,712 MiB to about 860, and graph capture and fragmentation both come out of it.

## Two speed ledgers: 3.4× from the model, 3.8× from speculation

![Four tiers of single-stream decode: two with speculation off, two on; 23.5 to 80 is the model, 80 to 306 is speculation](assets/fig2_speed_split.png)

The 23.5 on the 27B tier is the number without speculation: it was tried with MTP3 (three extra heads hung off the main model, guessing three tokens per step before verifying), and measured 17.6 tok/s — a quarter slower than with it off; at eight streams the gap was wider still (96.8 against 168.6), so it was turned off permanently.

The 35B-A3B tier runs with dflash2, drafting 7 tokens. Turn it off and short context falls from 306 to 80; with it on, 306.

So the 13× on this machine splits into two ledgers: with speculation off on both, 23.5 → 80, which is 3.4×, and this one comes from the model itself — more total parameters, but only 8 of 256 experts active per token, so each step reads less weight; 80 → 306 is 3.8×, and this one comes from speculative decoding.

The two tiers draw drafts from different sources — the 27B uses the model's built-in MTP heads, the 35B-A3B a separate dflash2 draft model — so this cannot support the claim that "speculative decoding never pays off on dense models". What is certain: on this machine it was negative on that tier and 3.8× on this one. Measure the acceptance rate before turning it on; the 35B-A3B's average accepted length is 5.3 / 7, with a 62% draft acceptance rate.

## Prefill: the dense tier is faster

Prefill speed: the 27B is 5400–7000 tok/s, the 35B-A3B is 2200–2970 tok/s. On this item the old tier is more than twice as fast.

The two numbers use different measurements: the 27B figure comes from the run log, the 35B-A3B figure is what the slope method gives after subtracting prefill and fixed overhead; they cannot be subtracted directly. But the order of magnitude is there: switching models did not buy faster prefill, and both tiers agree on that.

The impact on use is real: on the 35B-A3B, a 400K-token input takes 140 seconds of prefill alone; 770K tokens ran 20 minutes and was not done. The cost of the 10 full-attention layers grows with the square of the length; 1M is the interface limit, not the working limit — tasks are designed at 400K.

## Concurrency: half the streams, higher total

The 27B tier is eight streams totaling 168.6 tok/s, 21.1 per stream. The 35B-A3B is four streams totaling 315 tok/s, 79 per stream — half the streams, 3.7× faster per stream, and 1.9× the total.

`--max-num-seqs` drops from 8 to 4 — not out of fear of concurrency, but of context. The KV pool is 2.08M tokens; four streams each at 400K use 1.6M, which just fits. Open it to eight streams and each stream is left with only 260K, and long-context tasks have nowhere to sit.

Concurrency itself is not linear either. One group each running 512 tokens of output: 1 stream 119, 2 streams 192 total, 4 streams 315 tok/s — four streams are 2.6× one stream, while a single stream falls from 119 to 79. The 119 here is the whole-request average including prefill, not the same number as the 306 slope measurement in the table above. This knob tunes "serve more people" against "how fast one person runs" — not pure throughput.

## Needle recall: long context really works

The biggest worry before the swap was "the context is nominally 1M — how much can it actually remember?" Needle recall (reciting the archive ID back verbatim) hit all five tiers:

| Context | Needle depth | Result |
| --- | --- | --- |
| 7,762 tokens | 50% | Hit |
| 30,939 tokens | 50% | Hit |
| 123,763 tokens | 5% | Hit |
| 123,647 tokens | 95% | Hit |
| 386,303 tokens | 50% | Hit |

The 27B tier's long-document retrieval answered a planted needle correctly in a 67K document in 33.5 seconds. Both tiers pass; the 35B-A3B pushes the line out to 386K.

## An empty body is not a failure

The easiest thing to misjudge after the swap: this is a reasoning model, and the thinking process takes budget first. Give the budget too little and the API returns an empty body — not that the model cannot answer.

```text
Same question "What is a KV cache", two budgets
max_tokens=256     content: null        finish_reason: length    completion_tokens: 256
max_tokens=1024    content: 228 token   finish_reason: stop
```

In the 256 row, the completion burns all 256 tokens on thinking; to see whether it is actually thinking, look at the `message.reasoning` field, not `reasoning_content`. A batch of recall tests once reported 5 "failures"; on review they were all false failures from `max_tokens=64` truncation.

## When it is worth switching

**Switching to MoE pays off on old cards.** The 2080 Ti has no FP8 / BF16 hardware units; decode is stuck on reading the weights once from memory. Fewer active parameters (8 of 256 experts per token) and speculation amortization both hit that same bottleneck — which is why this is not as visible on new cards.

**Check three things before switching.** First, what KV precision the attention kernels accept: the 35B-A3B's sparse indexer takes only BF16 / FP8-E4M3 / NVFP4, and SM 7.5 has no BF16 — the fp16 tier is not slow, it does not start at all. Second, how many cards the minimum TP needs: at TP2, 19.63 GiB of weights per card OOMs outright; the four cards must be combined into one set, there is no two-copy split. Third, the speculative decoding acceptance rate: the 27B tier is exactly the case where turning it on made things slower.

**Do not plan against the nominal context.** Design tasks at 400K.

**When not to switch.** If the work is short Q&A, needs low time-to-first-token, or the context need stays at or under 256K, the dense tier is still enough: 168.6 tok/s across 8 streams, 94% prefix hit on long sessions, and a cold start that is slow but only slow once. What switching models buys is long context and per-stream speed under concurrency — not every item.

## One-line criterion

Within the same memory, every extra share the weights take, KV loses; what sets the rate is not the parameter count but how many bytes each step has to read and how many tokens one read produces. Of the 13× from 27B to 35B-A3B, 3.4× is written into the model architecture, 3.8× into a single switch, and the rest is memory bandwidth that did not change.

Machine and data: dual Xeon E5-2698 v4, 125 GiB memory, 4×RTX 2080 Ti 22 GB (modded), PCIe 3.0 without NVLink, Ubuntu 22.04.5, driver 580.178.04, vLLM 0.1.17 (`vLLM-2080Ti-Definitive` branch). The 27B tier was measured on 2026-11-19, the 35B-A3B tier on 2026-12-14.
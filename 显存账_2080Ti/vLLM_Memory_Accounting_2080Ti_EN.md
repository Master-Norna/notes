# vLLM's `gpu-memory-utilization 0.92` is not 92%: a 20 GB ledger on a 2080 Ti

Four 22 GB 2080 Ti cards, a dense 27B model in FP8. The startup log reports a KV pool of 694,181 tokens. Each card actually holds 20,473 MiB out of a 22,528 MiB ceiling — about 2 GB short.

That 20 GB is not all KV. Weights take about 6.9 GiB first, KV takes 10.6 GiB, and roughly 2.7 GiB go to activations, CUDA graphs, linear-attention state and communication buffers. `--gpu-memory-utilization 0.92` bounds the sum of all of them, not "92% of memory for KV".

| Item | Per card | How it is obtained |
| --- | --- | --- |
| Hardware ceiling | 22,528 MiB | what `nvidia-smi` reports |
| Budget at `0.92` | 20,726 MiB | 22,528 × 0.92 |
| Measured usage | 20,473 MiB | `nvidia-smi` after startup |
| FP8 weights | about 6,900 MiB | 29 GB ÷ 4 |
| KV pool | 10,847 MiB | 694,181 tokens × 16 KiB |
| Remaining | about 2,700 MiB | measured minus the two above |

The first two rows are quota; the last three are measurement and back-calculation. Take them one at a time.

![Every 2080 Ti's 22,528 MiB: about 6.9 GiB of weights, 10.6 GiB of KV, 2.7 GiB of everything else, 2.0 GiB unused](assets/fig1_memory.png)

## Weights first

The model is a dense 27B, FP8 e4m3, 128×128 block quantization, 29 GB of weight files. Sharded across TP4 that is 29 ÷ 4 = 7.25 GB per card.

GB against GiB matters here: 7.25 GB (decimal) is 6.75 GiB, or 6,914 MiB; treating it as 7.25 GiB adds about 500 MiB. vLLM's log and `nvidia-smi` speak MiB, and reading GB as decimal lands closer to reality.

In the official recipe the same model's FP8 weights are 14.28 GiB/GPU on two 32 GB cards in TP2, 28.56 GiB in total. This machine's 29 GB is 27.0 GiB decimal, about 1.5 GiB less; the gap is in how the vision tower and the MTP head are counted at load time. "About 6.9 GiB per card" is precise enough for the ledger; there is no need to fight over MiB.

## 29 GB is not 27B × 1 B

27B parameters at 1 B each in FP8 is 27 GB. The files hold 29 GB. The extra two GB are mostly the vocabulary embedding and the vision tower: 248,320 tokens by hidden 5,120 is 1.27 GB for the embedding alone; the vision tower has 27 layers at hidden 1,152 plus a patch projection.

That part does not shard evenly with TP. vLLM splits the embedding by vocabulary and keeps the vision tower separate, so per-card weights are not exactly 29 ÷ 4. The 7.25 GB figure is an approximation; the error is a few hundred MiB and gets absorbed into the "2.7 GiB remaining".

## 16 KiB per token

The model has 64 layers, only 16 of them full attention (`full_attention_interval: 4`); the other 48 are linear attention, whose state is fixed and does not grow with tokens. Ordinary KV counts only those 16 layers:

```text
per layer per token: 2 (K/V) × 4 (KV heads) × 256 (head_dim) × 2 B (fp16) = 4 KiB
whole model per token: 4 KiB × 16 layers = 64 KiB
TP4 per card per token: 64 KiB ÷ 4 = 16 KiB
```

694,181 × 16 KiB = 10.6 GiB, or 10,847 MiB.

That agrees with the official recipe. Qwen3.8-27B on two 32 GB 5090s, FP8 KV, TP2, reports 377,456 tokens in its startup log. FP8 KV is 1 B per element, so the whole model is 32 KiB per token and each card holds 16 KiB; 377,456 × 16 KiB = 5.76 GiB per card. Same arithmetic, different precision and card count, and both logs land on 16 KiB/token per card.

## How 694,181 is read

Two lines in the startup log:

```text
GPU KV cache size: 694,181 tokens
Maximum concurrency for 262,144 tokens per request: 2.65x
```

Before them is a memory analysis: `Available KV cache memory` gives the bytes handed to KV, and `GPU KV cache size` is that divided by the per-token size. Dividing one by the other recovers the 16 KiB per token used above.

The first line is the total allocatable tokens; the second is it divided by `--max-model-len`. 694,181 ÷ 262,144 = 2.648, printed to two decimals as 2.65×.

That "2.65×" says the pool holds 2.65 full-length requests, not that eight streams each get 256K. With `--max-num-seqs 8` the pool splits eight ways, about 86,800 tokens each (694,181 ÷ 8 = 86,773). Eight requests at full length do not fit; vLLM queues or preempts. To run at 256K, only one or two requests can be in flight.

## The remaining 2.7 GiB

20,473 − 6,914 − 10,847 = 2,712 MiB. It is not one item; at least these are in it:

- forward activations — `--max-num-batched-tokens 3200`, computed per batch during prefill;
- CUDA graphs — `cudagraph_mode: PIECEWISE`, six sizes captured: 4, 8, 12, 16, 24, 32, one graph each;
- fixed state for linear attention — 48 layers, `--mamba-cache-mode align` rounds it to blocks, tied to concurrency rather than token count;
- communication buffers — TP4 allreduces on every layer, and NCCL keeps its own buffers;
- allocator slack and fragmentation.

These do not separate, and vLLM does not report them item by item. The only checkable number is the total: compute weights and KV, and everything left over lands here.

## The pool is shared

With `--enable-prefix-caching`, requests that share a prefix reuse the same KV; on this machine long sessions hit 94%. The pool is not carved into fixed per-request slices, and a shared prefix is not counted twice.

Which means "86,800 per stream for eight streams" is the floor without prefix reuse. In practice several requests share the system prompt and long document prefixes, so more length runs at once; when prefixes differ, 86,800 is the number.

## 0.92 bounds the total

`--gpu-memory-utilization` means "at most this fraction of memory may be used by the vLLM process", weights, activations and KV pool included. 0.92 × 22,528 = 20,726 MiB is the ceiling; measured 20,473 MiB, 253 MiB below — headroom that was not consumed.

It does not promise KV a fixed share of that. At the same 0.92, more weights mean less KV.

On this machine 0.01 of the ratio is 225 MiB, about 14K tokens of pool at 16 KiB per token. So moving the parameter is not "loosen it a little"; it swaps the pool size directly.

The startup log also says: 0.92 is treated as 0.9096 after CUDA Graph profiling, and 0.9304 would be needed to get the original pool back. Profiling first takes a block to measure the graph peak, then redistributes by ratio; set too close to the ceiling and graph capture shrinks the pool.

The same effect is harsher on other cards. In the official recipe, 1×RTX 5090 running NVFP4 without `--enforce-eager` OOMs during CUDA Graph capture; at both 0.80 and 0.93 it leaves 47.06 MiB free, because the graph capture allocates outside the budget. It is not "raise the ratio and there is room"; where the budget does not reach, the ratio does nothing.

## The two-card ledger: weights dominate

The same machine also runs a two-card TP2 + int8 KV configuration, 128K context, 181K-token pool. Its ledger is completely different:

| Item | Per card |
| --- | --- |
| Weights (29 GB ÷ 2) | about 13.5 GiB |
| KV (int8, TP2, 16 KiB/token per card) | 181K × 16 KiB ≈ 2.8 GiB |
| Total | about 16.3 GiB |

On two cards the weights are the bulk and KV is only 2.8 GiB; on four cards it flips: weights drop to 6.9 GiB and KV rises to 10.6 GiB. That is why the two-card setup is fast single-stream (33–36 tok/s) yet capped at 128K: memory went to weights, and there is nowhere to put KV for a longer context.

The 10.6 GiB of KV on four cards does not come free either: total memory goes from 44 GiB to 88 GiB, per-card weights fall from 13.5 GiB to 6.9 GiB, and only then does the pool hold 2.65 full-length sessions. The price is an allreduce across QPI on every layer, and single-stream drops to 23.5 tok/s.

## The formula only covers full-attention layers

The 16 KiB above holds only for "16 full-attention layers + 48 linear-attention layers". A 64-layer all-full-attention model is 256 KiB per token, 64 KiB per card in TP4, and the same memory holds a quarter of the tokens; a sliding-window model is counted by window size, and tokens outside the window take no KV.

Read `full_attention_interval`, `num_key_value_heads` and `head_dim` from the config, and the KV per token falls out. Multiply by the pool and check once against the log.

## On another card, do these three sums first

To judge how long a context a card can serve, the order is fixed: weights, then KV per token, then divide the remaining memory.

Weights come from the model file size and precision, divided by TP; KV from the full-attention layer count, KV heads, head_dim and KV precision, divided by TP; what is left is the pool. `gpu-memory-utilization` decides only how much the process may use in total, never how much of that goes to KV.

The ledger on this four-card machine: a 22,528 MiB ceiling, a 20,726 MiB budget at 0.92, 6,900 MiB of weights, 10,847 MiB of KV, 2,700 MiB for the rest. Get any one of the three sums wrong and the pool will not match the log — and when it does not, check the weight unit first (GB or GiB), then how many layers the KV counted.

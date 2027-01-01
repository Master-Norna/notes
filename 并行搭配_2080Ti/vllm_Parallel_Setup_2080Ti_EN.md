# vLLM on four 2080 Ti: TP4 halves single-stream speed, and eight streams are what pay for the cards

Same machine, same model, int8 KV on both: four modded RTX 2080 Ti 22 GB cards in TP4 decode a single stream at half the speed of two cards in TP2, 14–21 tok/s against 33–36 tok/s.

What four cards buy is concurrency. Switching to fp16 KV, turning speculative decoding off and running eight streams gives 168.6 tok/s in total, 7.2× the four-card single-stream number.

None of this came from tuning. Five configurations were tried one after another; the last one is what stayed. The table holds the results, and the rest of the note follows the order they were tried in.

| Configuration | Context | Short context | 90K decode | 8 streams | KV pool (tokens) |
|---|---|---|---|---|---|
| 2 cards, TP2, int8 KV | 128K | 33–36 tok/s | 2.3 | n/a | 181K |
| 4 cards, TP4, int8 KV | 256K | 14–21 | 1.0 | n/a | 1.19M |
| 4 cards, TP4, fp16 KV, MTP3 | 256K | 17.6 | 17.6 | 96.8 | 634K |
| 4 cards, TP4, fp16 KV, MTP off | 256K | 23.5 | 23.5 | 168.6 | 694K |
| PP2×TP2 | 256K | n/a | n/a | 17.8 (4 streams) | n/a |

All rows: one machine, one Qwen3.8-27B-FP8, vLLM 0.1.17 on the SM 7.5 branch, collected 2026-11-19. "Short context" means under 4K.

The model is a dense 27B, not an MoE, with FP8 weights (e4m3, 128×128 blocks) totalling 29 GB. Sharded across TP4 that is 7.45 GB per card and everything else goes to KV; across TP2 it is 14.5 GB per card, leaving under 7.5 GB of the 44 GB total for KV. Native context is 262144, with no YaRN extension.

The cards are four 2080 Ti units modded to 22 GB (TU102, compute capability [SM 7.5](https://developer.nvidia.com/cuda-gpus)) on a dual-socket X99 board: two Xeon E5-2698 v4 (40 cores, 80 threads), 125 GiB of memory, Ubuntu 22.04.5.

## Look at how the four cards are wired first

```
        GPU0    GPU1    GPU2    GPU3    CPU Affinity   NUMA
GPU0     X      PHB     SYS     SYS     0-19,40-59      0
GPU1    PHB      X      SYS     SYS     0-19,40-59      0
GPU2    SYS     SYS      X      PHB     20-39,60-79     1
GPU3    SYS     SYS     PHB      X      20-39,60-79     1
```

They come in pairs: GPU0 and GPU1 hang off CPU0's PCIe root, GPU2 and GPU3 off CPU1's. Within a pair the link is [PHB](https://docs.nvidia.com/deploy/nvidia-smi/index.html), the same root bridge; across pairs it is SYS, which crosses QPI, lands in the other NUMA node's memory and comes back.

`nvidia-smi topo -p2p` reports CNS for every pair: no direct memory path between any two cards, and no NVLink. GPU2 also runs at Gen3 x8 while the other three are at x16.

![The wiring: two pairs, PHB inside a pair, SYS across pairs, no P2P](assets/fig1_topo.png)

That table already fixes half of the results below. TP2 uses GPU0 and GPU1, and each layer's allreduce stays inside the pair; TP4 crosses QPI on every layer, landing in the far NUMA node's memory and back. vLLM's [custom allreduce](https://github.com/vllm-project/vllm) disables itself automatically beyond two PCIe cards without P2P, leaving [NCCL](https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/index.html) to go through memory. Going from two cards to four does not double the communication cost: it switches to a much slower path.

GPU2 also has the worst cooling: 83 °C at 80% fan, it is the first card to throttle on a long run.

## Two cards in TP2: the fastest single stream, capped at 128K

The first setup was two cards, int8 KV, a pool of 181K tokens, 1.38× of 131072.

Short context ran at 33–36 tok/s, the fastest this machine has done on one stream. Pull the context to 90K and it drops to 2.3 tok/s. The four-card row drops to 1.0 at the same point; both lines collapse, and the reason is in the next figure.

## Four cards in TP4 with int8 KV: memory is there, long context falls to 1 tok/s

With all four cards in use, weights are 7.45 GB per card and the int8 KV pool reaches 1.19M tokens, 4.5× of 262144.

Short context drops first: 14–21 tok/s, exactly half of two cards. The allreduce across QPI is paid on every layer, and therefore on every token.

At 90K context it is 1.0 tok/s.

![KV precision against context length: the two fp16 lines stay flat, both int8 lines collapse](assets/fig2_kv_decode.png)

Two groups of lines, two completely different shapes. The fp16 lines are flat (23.5 and 17.6), 43 ms per token, unchanged out to 90K. Both int8 lines collapse: 2.3 on two cards, 1.0 on four. Whether it collapses has nothing to do with the number of cards, only with context length.

Every generated token reads the whole KV segment out of memory once. int8 halves the bytes of that read, at the cost of a dequantization step per element whose work grows with context length. The extra memory from four cards ends up buying a long context that cannot run.

## fp16 KV with speculative decoding: a quarter slower with it on

Switch to fp16 and turn MTP on along the way: three MTP heads behind the main model, three guessed tokens per step, verified in parallel. The KV pool is 634K tokens, enough for 2.4 full-length sessions; the long context that dropped to 1 tok/s in the previous row runs here.

The server log reports 1.22 accepted draft tokens per step, against 1 token per step without speculation. Measured single-stream throughput is 17.6 tok/s, a quarter below the 23.5 with MTP off; it is slower with the feature on. Three heads mean an extra forward pass and an extra sync every step, plus 60K tokens of KV, and that costs more than the saved steps. At eight streams the gap widens: 96.8 with MTP, 168.6 without, the only difference between the two launches being that switch.

This configuration is permanently off.

## PP2×TP2: 17.8 tok/s across four streams

One more idea: split the four cards into two groups, TP=2 inside a group and PP=2 between them. Each layer's allreduce then stays inside a group, and only inter-layer activations cross, which is far less traffic.

Measured: 17.8 tok/s over four streams, 4.45 per stream.

Both PP stages need work to avoid idling. At four streams the first stage waits for the second and then the second waits for the first, each idling in turn, and the bubbles eat up the communication saved. Eight streams might fill it, but by then TP4 was already at 168.6, with no reason to go back and try.

## The configuration that stayed: fp16 KV, MTP off, eight streams

The launch arguments that stayed, only the lines that relate to the rows above:

```text
--tensor-parallel-size 4 --pipeline-parallel-size 1
--dtype half --quantization fp8
--max-model-len 262144
--max-num-seqs 8 --max-num-batched-tokens 3200
--kv-cache-dtype auto            # lands on fp16
--enable-chunked-prefill --enable-prefix-caching
--async-scheduling
--gpu-memory-utilization 0.92
```

Each card holds 20,473 MiB of 22,528 MiB, the KV pool is 694,181 tokens, 2.65× of 262144; with eight streams each gets 86,800 tokens on average.

| Metric | Value |
|---|---|
| Single stream | 22–25 tok/s (log: 22.3 / 23.9 / 24.5) |
| 8 streams, total | 165–170 tok/s |
| Prefill | 5,400–7,000 tok/s |
| Decode per token | about 43 ms, constant |
| Prefix cache hit | 94% (long sessions) |
| 67K long-document retrieval | 33.5 s, buried fact found |
| Cold start | 3–5 minutes (engine init 115 s, of which CUDA Graph compilation 90 s) |

Outside the gateway there is one more gate: eight active streams, at most two queued, the 11th rejected outright. That limit is hard-coded in the gateway: better to hand a new request a 429 immediately than let the queue stretch first-token latency without bound.

This configuration is not the best in every column. Short context at 23.5 is slower than the two-card setup's 33–36, and a 3–5 minute cold start is not fast. It wins on 256K and concurrency: 168.6 across eight streams, 7.2× a single stream.

If all you need is short question-answering, two cards are the better deal, 40% faster per stream and a shorter cold start. This machine runs 256K contexts, which is why this configuration stayed.

## How these numbers were read

The numbers above come from two places: the startup log and `nvidia-smi`.

KV pool capacity is in the startup log; the engine reports a total once initialization finishes, and 694K comes from there. Tokens per second are counted per request in the run log: one request for a single stream, eight sent at once for eight. The 43 ms needs no separate measurement: take the reciprocal of 23.5.

Topology and occupancy belong to `nvidia-smi`:

```text
nvidia-smi topo -m                 # PHB or SYS between each pair
nvidia-smi topo -p2p               # any direct memory path; all CNS means none
nvidia-smi dmon -s pucvmet -c 5    # utilization, temperature, memory, one line every five seconds
```

The deadlock is obvious once you look: utilization pinned at 0 in `nvidia-smi`, `Running: 1` stuck in the vLLM log, and the client receiving not a single byte. All three together are the signature.

## `safe` to `auto`, 21% faster

The SM 7.5 patch path ships its own switch:

```text
VLLM_SM75_SPEC_SYNC_MODE=auto
```

The launch script had it hard-coded to `safe`, which means one extra full-stream sync per step. Switching to `auto` made the same eight-stream load 21% faster.

It is not an upstream argument; the branch added it to run at all on cards without FP8 hardware. When changing branches or upgrading, the first thing to check is whether it has been set back.

## A prefill scheduler that deadlocks

The branch also carries `qwen_sched.ExclusivePrefillScheduler`, written for fast prefill on int8 KV: let prefill take a whole round instead of competing with decode.

Under fp16 KV with eight streams it deadlocks the queue. The symptom is three things at once: GPU at 0% in `nvidia-smi`, `Running: 1` in the vLLM log, and the client receiving nothing. The GPU idles, the engine says one request is running, the caller waits, and nothing moves.

Removing it and going back to the stock scheduler, the same load finishes normally. The prefill/decode trade-off is left to `--max-num-batched-tokens` (3,200 now) and [chunked prefill](https://docs.vllm.ai/en/latest/configuration/optimization/).

## On a new machine, measure P2P first

In hindsight, the order these five configurations were tried in is backwards.

Given a second run, `nvidia-smi topo -p2p` goes first. On a machine with NVLink or P2P, four cards in TP4 is additive; on this X99 board, past two cards every layer's allreduce crosses QPI and TP4 single-stream is necessarily slower than TP2. No need to try four more configurations to learn that.

Next, decide how long a context the machine is meant to serve. int8 KV looks like the only way out when memory is short, but what it buys is 1 tok/s at 90K. When context is long, suspect KV first, before anything else.

Speculative decoding comes after KV, and measure the acceptance rate first. Here it is a quarter slower with the feature on, and the three heads' memory is not worth paying for.

PP comes last. It needs concurrency, not card count.

Machine and data: dual Xeon E5-2698 v4, 125 GiB memory, 4×RTX 2080 Ti 22 GB (modded), Ubuntu 22.04.5, driver 580.178.04, PyTorch 2.11.0+cu128, vLLM 0.1.17 (`vLLM-2080Ti-Definitive` branch). Collected 2026-11-19.

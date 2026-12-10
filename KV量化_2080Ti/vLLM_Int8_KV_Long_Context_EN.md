# vLLM's int8 KV drops to 1 tok/s at 90K context: the memory it saves, long prompts repay in compute

Four RTX 2080 Ti 22 GB cards, one 27B model. Swap the KV cache from fp16 to int8 and the pool goes from 694K tokens to 1.19M. The bill sits in the 90K column: decode falls from 23.5 tok/s to 1.0.

Same machine, same model, and an MTP switch and a scheduler also sit between the two tiers; but short context differs by only 2–9 tok/s while 90K differs by 23×, so the gap does not come from there.

| Configuration | KV | Pool | Short context | 90K decode |
| --- | --- | --- | --- | --- |
| 2 cards, TP2 | int8 | 181K | 33–36 tok/s | 2.3 tok/s |
| 4 cards, TP4 | int8 | 1.19M | 14–21 tok/s | 1.0 tok/s |
| 4 cards, TP4 | fp16 | 694K | 23.5 tok/s | 23.5 tok/s |

Two cards and four cards also differ in how they are parallelized, so the rows are not directly comparable; the table is only for reading the two numbers inside one row — short context against 90K.

## The pool really is bigger

The int8 pool on four cards is 1.19M tokens, 4.5 times 262144, and eight streams still get about 149,000 each on average. The fp16 tier is 694K, 2.65 times 262144, 87,000 each at eight streams.

1.19M sounds large, but split eight ways it is 149,000 a stream. Eight streams all at 262144 need a pool of 2.09M tokens, which four cards cannot hold; fp16's 694K is 87,000 a stream. Neither tier fills 8 × 256K, and the 500,000 tokens int8 adds buy 60,000 more per stream.

Neither pool comes from squeezing memory to the last byte; available memory and `--max-model-len` settle it together. Changing the KV bit width only turns the same memory into more tokens.

The two-card ledger is tighter: 128K context, an int8 pool of 181K, 1.38 times 131072. On fp16, halving for the bit width gives about 90,000, which does not hold a single 128K session — that is why the two-card setup has always carried int8.

## Short context hides it

Four cards on int8 run 14–21 tok/s at short context. Not a pretty number, but usable; two cards on int8 give 33–36, and that gap comes from how they are parallelized, not from KV. Both tiers still move at short context; the problem is that neither makes it to long context.

## The 90K column

Same int8 tier, context pulled to 90K: 1.0 tok/s on four cards, 2.3 on two. Four cards spend 1 second on every generated token, two cards 435 ms.

The fp16 tier is still 23.5 tok/s at 90K, 43 ms per token, the same as at short context. The line from this machine — "decode is about 43 ms per token, constant, it does not move with context length" — is describing this tier.

23× apart. Not "long context is slow" but "int8's long context is slow".

The two-card tier has the same shape: 33–36 at short context, 2.3 at 90K, 14–15× apart. Its pool is only 181K, and 90K already spends half of it; go longer and the pool fills before the speed has a chance to fall any further.

## Why it breaks first on long prompts

Every decode step, attention reads the whole KV segment once. With fp16, the KV goes into the arithmetic as soon as it is read; with int8, it has to be dequantized back to fp16 first.

At short context that step hides behind the weight read: each card's ~7 GiB of weights is read regardless, and dequantizing a few K tokens of KV is a rounding error. At 90K the KV volume comes up: 16 KiB/token × 90,000 ≈ 1.4 GiB per card, and the elements to dequantize per card are 90K × 8,192, about 740 million; across four cards close to three billion.

The 2080 Ti is Turing, SM 7.5, with no FP8 units. int8-to-fp16 conversion has to land on ordinary CUDA cores, with no hardware instruction available. The memory saved is real and the extra step is real; it just does not show at short context.

Prefill is not affected. Prefill takes the whole prompt in one pass, so the dequantization spreads over a few thousand tokens, negligible next to the matrix multiplies. The slowdown is decode only: every generated token reads the whole KV segment again and dequantizes it again. So an int8 machine suits long prompt, short output — read a long document, answer one sentence — and does not suit long conversation, continuous generation.

Concurrency amplifies it. At eight streams every stream reads its own KV, so the dequantization total scales with the stream count; fp16 only reads, with no extra arithmetic. The int8 tier was not measured at eight streams, but four cards at 90K on a single stream are already at 1.0, and eight will not be better.

The cost grows linearly with context: the elements one decode step has to dequantize are proportional to the tokens already generated. The bigger the pool, the easier it is to walk into that range; fp16's 43 ms does not move with context, so the bigger the pool, the further apart the two tiers drift.

## The fp16 counter-example

On the same machine, four cards on fp16 are still at 23.5 tok/s at 90K. That says two things: long context by itself is not slow, and the memory read has not become the bottleneck; what is slow is int8's dequantization step.

The eight-stream numbers say the same. fp16 with MTP off totals 168.6 tok/s across eight streams; the int8 tier was not measured at eight streams — it is down to 1.0 at 90K on a single stream, and eight would only be worse.

## With enough memory, do not switch

Four cards total 88 GiB. The fp16 pool is 694K tokens, 2.65 times 262144, 87,000 a stream at eight — eight 80,000-token sessions can run in parallel.

The 500,000 tokens int8 adds go unused on this machine. What they buy is 1 tok/s at 90K, where fp16 sits at 23.5. The launch argument that stayed is [`--kv-cache-dtype auto`](https://docs.vllm.ai/en/latest/configuration/engine_args.html), which lands on fp16, and not without reason.

The int8 configuration also came with `qwen_sched.ExclusivePrefillScheduler`, giving prefill a round of its own so it does not compete with decode. It was written for int8's fast prefill; on fp16 with eight streams it deadlocks the queue — GPU at 0%, `Running: 1`, the client hanging — and it has been removed outright. What int8 comes with is not just a bit width; it is a whole set of scheduling that makes room for it.

The two-card tier is the other way round: 44 GiB of memory in total, a 128K context that wants a 181K pool, and halving for fp16 no longer fits. It has no choice but int8, with context pressed down into the short question-answering range.

The real trade on two cards is not int8 against fp16, it is 128K context against fp16 speed. int8 buys 1.38× the pool at 2.3 tok/s at 90K; fp16 gives about 90,000 tokens, a 128K session will not fit, and 90K leaves little room. Want long context and you accept the cost; want speed and you bring session length down.

## When it is worth it

When memory is short and context is short too, int8 is the only way to stretch the pool to 128K; the two-card tier's 33–36 tok/s also says it is not slow at short context.

For a long-document service with memory to spare, the fp16 pool already covers 2.65× the context, and there is no reason to pay one token per second for the extra pool.

Reproducing the two numbers needs no load-testing framework: build two prompts from the same text, one at 1K tokens and one at 90K, ask for 32 output tokens each, and divide the wall time by 32.

```python
import time
import requests

def rate(prompt, n=32):
    t = time.perf_counter()
    requests.post("http://127.0.0.1:8000/v1/completions", json={
        "model": "qwen3.8-27b", "prompt": prompt,
        "max_tokens": n, "temperature": 0}, timeout=600)
    return n / (time.perf_counter() - t)

print(rate("x" * 4000), rate("x" * 360000))
```

The `x` counts assume about 4 characters per token in English; for accuracy use a real long document, since BPE merges repeated characters and the token count will not line up. The difference between short context and 90K is exactly the difference the KV read and the dequantization make.

Measure how long a context you need to serve before deciding the KV bit width. The bit width is chosen for memory, not for speed: every byte saved comes back, at read volume, on every step of a long prompt.

# Stage 2 | Restoring a cached prompt on the RTX 5060 Ti

**Experimental, off by default.** On 29 December 2026, the two cached repeats
reached the first token in 142.73 and 164.86 ms. The [previous build](RESULTS.md)
took 1,055.61 to 1,538.67 ms on four repeats. The new run also had **lower
decode throughput and higher total time**. Keep the existing launch profile
until a paired retest resolves those differences.

## What changed

With staged Q8_0 KV and the whole cache on the GPU, Qwen4 allocates a pinned
host mirror for the full configured context. Each cold restore cleared the
mirror above the restored position, even while it was unused. In a separate
28-token diagnostic run, resuming took 975 to 1,352 ms on three repeats.
The engine logged just 47 to 89 ms for the row restore within each resume.

[The patch](https://github.com/akruglikov/PolyStrata/commit/c94c74432daafa341af0b7de75f54dddc0114ff8)
zeros the mirror at allocation and skips redundant host clears while it
remains pristine. The first attempt to copy KV to the host permanently
disables the shortcut for that allocation, including on failure or subsequent
promotion. GPU KV and index clearing stay unchanged. The switch targets
single-sequence CUDA Qwen4 with staged Q8_0 KV.

## Measurements

[Stage 1 data](stage-1.csv) | [Stage 2 data](stage-2.csv) | [Runner](measure.py)

| Metric | Stage 1 tuned, tune18 and tuneB | Stage 2 tuned, new1 |
|---|---:|---:|
| Launches / requests | 2 / 24 | 1 / 12 |
| Median first token, cached long (ms) | 1,270.25 | 153.80 |
| Median first token, initial long (ms) | 3,897.37 | 4,362.09 |
| Median first token, short (ms) | 347.80 | 370.33 |
| Decode tokens/s | 59.46 | 53.76 |
| Seconds per 12 requests, excluding load and warmup | 49.58 | 51.03 |
| Model load time (s) | 63.57 and 58.15 | 73.06 |
| Draft acceptance | 65.12% | 65.36% |

The observed cached median dropped 87.9% (about 1.12 s). Decode throughput
fell 9.6% and total request time rose 2.9%. These runs took place in different
sessions. Startup now includes a one-time zero fill. The measurements cannot
isolate its cost or attribute the decode difference to this change.

The engine used the same model, expert profile, runtime arguments and tokenized
inputs as the [stage 1 tuned fork](RESULTS.md). Each cached request reused 3,593
of 3,594 tokens. The three known-answer checks and the C++ host KV restore
range tests passed. The new run matched 2/12 and 3/12 full completions from
the previous runs. Quality and the switch to an active host ring still need
dedicated testing. The 128,000-token staging threshold was never reached.

## Reproduction

Use the [benchmark setup](README.md) and the same stage 2 binary for both
settings. Keep `STRATA_POLY_SMALL_SWAP=1`, `--expert-swaps 4` and
`--draft-cache-boost 3` fixed. Set `STRATA_POLY_ZERO_STAGED_Q8` to `0` for
the control and `1` for the experiment. Restart the engine between launches.
Run in both orders on an otherwise idle GPU. The initial new1 run used `1`
before the runner recorded the new flag in its environment log.

[Next experiment on the draft vocabulary](DRAFT-VOCAB.md)

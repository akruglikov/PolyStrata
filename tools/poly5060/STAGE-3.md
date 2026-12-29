# Stage 3 | Measuring the expert swap ranker

**Keep the asynchronous default.** On the RTX 5060 Ti, foreground ranking
reduced measured ranker time from 0.161 to 0.076 ms/token. Throughput went
from 66.65 to 65.82 tokens/s (−1.25%). The control runs varied by much more.
See the [model results](#model-results) and [CPU microbenchmark](#cpu-results-on-xeon-e5-1650-v4).

In the [stage 1 tuned runs](RESULTS.md), the engine used previously computed
swap candidates on 25 of 1,235 attempts (tune18) and 31 of 1,203 (tuneB).
That gives 2.30% across the two process lifetimes, including warmup and
correctness probes. The background thread actually computed 7,530 rankings.
New requests can replace earlier predictions before the engine uses them.
These counts measure reuse of rankings, separate from expert cache hits.

[The new switch](https://github.com/akruglikov/PolyStrata/commit/621f8dea099a61725bcdf3042e74a6a451208699)
`STRATA_POLY_SYNC_RANK=1` skips the prediction worker and uses the existing
foreground fallback. It retains the scratch buffers, single-pass selector,
expert-use accounting and asynchronous weight uploads. Keep
`STRATA_POLY_ASYNC_SWAP` at its default, since disabling that changes more
than the worker.

## CPU results on Xeon E5-1650 v4

Median microseconds per decision, lower is better. Each cell uses eight
process means of 2,000 decisions. Times include fixture setup per step and
checksum updates. The optional 500 us gap is measured and subtracted in
both modes. It gives the worker an opportunity to finish before consumption.

| Reuse when asynchronous | Predictions per step | Gap (us) | Async (us) | Foreground (us) | Time change |
|---|---:|---:|---:|---:|---:|
| 0% | 1 | 0 | 249.90 | 125.05 | -50.0% |
| 2.3% | 1 | 0 | 253.21 | 123.92 | -51.1% |
| 100% | 1 | 0 | 193.38 | 123.40 | -36.2% |
| 2.3% | 3 | 0 | 552.24 | 121.62 | -78.0% |
| 2.3% | 1 | 500 | 196.81 | 127.49 | -35.2% |
| 100% | 1 | 500 | 93.40 | 130.82 | +40.1% |

[All 96 measurements](stage-3-cpu.csv) | [C++ fixture](../../engine/src/poly/swap_rank_bench.cpp) | [Paired runner](rank_bench.py)

The fixture uses the real engine methods for prediction, validation and
ranking. It constructs the resident mask for the foreground call, simulates
two trade classes and selects four pairs among 10,496 experts. The 3,769
resident entries match the count reported by both tuned runs. Placement,
scores, prediction errors and the gap are synthetic. On forced misses,
even steps change the predicted length and odd steps change usage.
The three-prediction case is a stress test. The GPU, model and transfers
are absent. Production work can overlap and change the cost substantially.

The runner alternates order, checks hit counts and compares expert-pair
checksums. The async warmup also compares 256 rankings against the foreground
method, including gains. Pair checksums matched for all 16 launches. Separate
checks with profiling enabled passed with both the original and bounded
selectors. The full-reuse case with a gap favors the worker. This is why
the experiment stays opt-in.

## Reproduce the CPU comparison

Use a separate Release build with the same sources, flags and libraries as
`strata-poly`, substituting `src/poly/swap_rank_bench.cpp` for
`src/poly/main.cpp` in the executable target. Keep the normal CLI build
separate. The local test used MSVC x64 and the CUDA SM120 build's objects,
with the benchmark entry point relinked in place of the CLI. Run
`python tools/poly5060/rank_bench.py BENCH_EXE results.csv` with the
runtime DLLs on PATH. The Python runner enables bounded selection and
disables timers for the paired measurements.

## Model results

On 29 December 2026 the [stage 1 machine and model](RESULTS.md#test-conditions)
ran the same SM120 binary in four new processes, with the stage 1 tuned
settings and stage 2 switch off. Each process used a 64-token warmup and
three rounds of four prompts at 192 tokens each, temperature 0, seed 42.
The totals cover 48 requests and 9,216 output tokens. Loading, warmup and
short answer checks are excluded.

[Request timings](stage-3.csv) | [Decode profiles](stage-3-profile.csv)

| Launch order | Experts in VRAM at load | Initial MTP threshold | Tokens/s | Time for 12 requests (s) |
|---|---:|---:|---:|---:|
| async1 | 4,314 | 0.47 | 62.91 | 46.03 |
| sync1 | 4,283 | 0.47 | 64.76 | 44.63 |
| sync2 | 4,442 | 0.46 | 66.91 | 43.44 |
| async2 | 4,474 | 0.46 | 70.85 | 41.33 |

| Metric | Async | Foreground |
|---|---:|---:|
| Output tokens / total decode seconds | 66.65 | 65.82 |
| Mean seconds per 12 requests including prompt processing | 43.68 | 44.04 |
| Code (tokens/s) | 77.13 | 79.04 |
| Russian (tokens/s) | 66.30 | 66.58 |
| JSON (tokens/s) | 55.69 | 51.76 |
| Long (tokens/s) | 71.37 | 72.55 |
| Median first token, short (ms) | 320.44 | 312.82 |
| Median first token, initial long (ms) | 3,696.49 | 3,626.53 |
| Median first token, cached long (ms) | 1,229.78 | 1,213.36 |
| Draft acceptance | 65.46% | 65.81% |
| Expert cache hits | 80.82% | 80.36% |

The first pair favored foreground and the second favored async. Available
VRAM varied at load, the cache could resize between requests, and the
[initial draft threshold](../../engine/src/poly/main.cpp) depends on expert
placement. The measurements cannot attribute the speed difference to the
worker alone. All 12 known-answer probes passed. Four of the 24 paired
completions matched token for token. The two async controls matched on
1/12. The probes do not establish overall output quality.

### Profile during generation

| Metric | Async | Foreground |
|---|---:|---:|
| Ranker on caller (ms/token) | 0.1606 | 0.0759 |
| Ranker as share of decode | 1.07% | 0.50% |
| Prediction submission (ms/token) | 0.0954 | 0 |
| Wait on ranker condition variable (ms/token) | 0.0003 | 0 |
| Foreground computation (ms/token) | 0.0635 | 0.0759 |
| CPU expert time reported by engine (ms/token) | 6.4716 | 6.8579 |
| Host wait in sync_st (ms/token) | 0.7953 | 0.8298 |
| Route wait (ms/token) | 0.0184 | 0.0086 |
| Staging wait (ms/token) | 0 | 0 |
| Expert weights sent to GPU (MiB/token) | 3.98 | 3.95 |
| GPU utilization, 277 samples per mode | 86.18% | 85.04% |
| Memory utilization, sample mean | 40.48% | 39.21% |

Async submitted 7,261 predictions and reused 135 of 2,320 attempts (5.82%).
The other 2,185 attempts failed the prediction availability or shape check.
The caller spent most of its ranker time submitting predictions. Waiting
for the background thread took very little time. CPU expert execution is
a larger interval to investigate. Its overlap with GPU execution prevents
converting that interval into a potential speedup.

## Reproduce the GPU comparison

Use the [same benchmark setup](README.md), with the stage 2 option disabled,
to run both modes on the same idle board and binary. Keep the draft
vocabulary unchanged. Example in PowerShell with fresh labels:

```powershell
$env:STRATA_POLY_SMALL_SWAP = "1"
$env:STRATA_POLY_ZERO_STAGED_Q8 = "0"
$env:STRATA_POLY_SWAP_PROFILE = "1"
foreach ($label in "async1", "sync1", "sync2", "async2") {
    $env:STRATA_POLY_SYNC_RANK = if ($label.StartsWith("sync")) { "1" } else { "0" }
    python -B "$scripts/measure.py" $label $modified $config --tools $tools --sample-gpu 0 --extra --expert-swaps 4 --draft-cache-boost 3
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/swap_report.py" async1 sync1 sync2 async2 --csv profile.csv
python -B "$scripts/report.py" async1 sync1 sync2 async2 --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools async1 sync1 sync2 async2
```

The [profile](../../engine/src/poly/swap_profile.hpp) covers the single-sequence
decode interval. `rank_ms` sums prediction submission, validation and
foreground fallback on the calling thread. `wait_ms` is already included.
`shape` counts unsuitable or missing predictions before validation.
`state` counts changes to recency, residency or pending entries.
`sync_ms` times host waits in `sync_st` after servicing CPU requests
(`bell_ms`). `use_ms` overlaps these timers. Engine stats include CPU
expert time, route and staging waits, expert counts and bytes sent to the
GPU. These intervals can overlap. Do not sum them to estimate GPU time.
[swap_report.py](swap_report.py) also averages board-wide NVIDIA samples
between first token and DONE. These are utilization samples at 250 ms
intervals, with no attribution to individual kernels.

Confirm any throughput gain with fresh labels, timers off and no GPU sampler.
Compare individual tasks, answer checks and total time before changing a
default. Keep raw logs, model paths and token IDs local.

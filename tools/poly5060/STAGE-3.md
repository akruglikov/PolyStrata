# Stage 3 | Measuring the expert swap ranker

**CPU microbenchmark only.** The default remains asynchronous. No change in
model throughput has been established for this stage.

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

## GPU comparison pending

The CUDA Release build compiled and linked. A separate protocol fixture exercised the profile message, GPU
sampling and report parser. Model-level speed, output checks and timing on
the RTX 5060 Ti remain unverified for this stage.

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

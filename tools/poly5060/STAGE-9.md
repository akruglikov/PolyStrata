# Stage 9 | CPU down projection on RTX 5060 Ti

**Keep the default of 16 output rows per CPU task.** A 32-row chunk
had the lowest median time in four of six CPU fixture cases, but the
model averaged 62.08 vs 62.52 tokens/s (−0.70%). Each size won two pairs.

[108 CPU timings](stage-9-cpu.csv) · [Fixture](cpu_down_bench.cpp) · [CPU profile](STAGE-7.md)

## Change

`STRATA_POLY_DOWN_ROWS=32` or `64` changes the CPU down projection task
size for 2,048 embedding and 512 intermediate dimensions with Q5_K or Q6_K
down weights. The default and unrecognized values use 16. T-MAC retains
its own tile size. At this width, the three sizes create 128, 64 or 32
tasks per down projection. Larger tasks reduce work queue operations and
can increase load imbalance. The experiment leaves accumulation order and
the gate and up products unchanged.

## CPU fixture

Six workers on the [stage 1 machine](RESULTS.md#test-conditions) ran
the full CPU expert path with synthetic weights and inputs. The two
combinations match the model's 24 Q4_K / Q6_K and 17 Q5_K / Q5_K layers.
Each input row uses two experts, one shared across rows. The fixture
rotates through 64 sets of weights. For each shape, 64 untimed calls
feed a checksum over every output float, followed by 512 timed calls.

All six checksums matched the pre-change build for each of the 18
candidate launches and a separate invalid-setting control. This checks
the fixed fixture inputs on this host. No weights or generated answers
are in the data.

Median microseconds per call across six launches, lower is better.
Percentages compare the median with 16 rows per task.

| Gate and up / down | Input rows | 16 | 32 | 64 | 32 vs 16 | 64 vs 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q4_K / Q6_K | 1 | 203.63 | 200.79 | 202.75 | -1.40% | -0.43% |
| Q4_K / Q6_K | 3 | 461.46 | 438.45 | 443.11 | -4.99% | -3.98% |
| Q4_K / Q6_K | 6 | 854.17 | 806.28 | 809.22 | -5.61% | -5.26% |
| Q5_K / Q5_K | 1 | 185.28 | 185.51 | 186.13 | +0.13% | +0.46% |
| Q5_K / Q5_K | 3 | 419.00 | 421.61 | 433.72 | +0.62% | +3.51% |
| Q5_K / Q5_K | 6 | 779.59 | 758.55 | 771.37 | -2.70% | -1.05% |

## Reproduction

Build a separate Release executable with the same flags, objects and
libraries as `strata-poly`, replacing `main.cpp` with `cpu_down_bench.cpp`.
Use the normal CLI for model measurements. Set `$bench` to the fixture path
and run in a fresh directory. Compare each checksum with the corresponding
case linked against the unchanged [engine](https://github.com/akruglikov/PolyStrata/commit/5184e2787bd01ad069e5ac3f537984e00f5cbf36).
CSV `block` indexes the six permutations, `launch` the order in each.

```powershell
$block = 0
foreach ($order in "16 32 64","32 64 16","64 16 32","64 32 16","32 16 64","16 64 32") {
    $block++
    foreach ($size in $order.Split(" ")) {
        $env:STRATA_POLY_DOWN_ROWS = $size
        & $bench | Set-Content -Encoding ascii "cpu-$block-$size.csv"
        if ($LASTEXITCODE) { throw "CPU fixture failed" }
    }
}
```

## End-to-end test

[All 144 requests](stage-9.csv) · [Code under test](https://github.com/akruglikov/PolyStrata/commit/0aacf2bae68547c6ba93a8e8749ddfb76f90a68d)

Eight processes on 29 December 2026 ran the same build with either 16 or
32 rows, alternating the starting size across the two groups of four runs.
Each letter pairs adjacent processes. All had 3,966 resident experts, MTP
threshold 0.48 and standard draft vocabulary. The bounded selector was off
following [stage 8](STAGE-8.md). No sampling or profiling was active.
Each mode generated 13,824 measured tokens. Rates use total tokens over
summed decode seconds. TTFT measures median time to first token.

| Task | 16 rows | 32 rows | Change | Pair A | Pair B | Pair C | Pair D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 62.52 | 62.08 | -0.70% | -0.03% | +1.22% | -5.29% | +1.59% |
| All Russian | 64.50 | 64.39 | -0.17% | +0.29% | +3.27% | -4.92% | +1.03% |
| B-tree | 67.08 | 67.18 | +0.15% | -0.19% | +7.53% | -6.57% | +0.54% |
| Story | 57.55 | 57.88 | +0.57% | +2.72% | +1.65% | -3.55% | +1.55% |
| Itinerary | 70.26 | 69.30 | -1.37% | -2.10% | +0.87% | -4.82% | +0.89% |
| Python | 68.43 | 66.63 | -2.63% | -0.23% | -1.40% | -8.98% | +0.68% |
| JSON | 48.97 | 48.27 | -1.42% | +0.26% | -0.46% | -7.03% | +1.90% |
| Long log | 69.32 | 69.75 | +0.62% | -1.22% | -0.22% | +0.16% | +3.99% |

| Metric | 16 rows | 32 rows |
| --- | ---: | ---: |
| Tokens/s | 62.52 | 62.08 |
| Mean seconds for 18 requests | 66.08 | 66.52 |
| Short TTFT (ms) | 332.88 | 333.19 |
| First long TTFT (ms) | 3,659.38 | 3,653.92 |
| Cached long TTFT (ms) | 985.94 | 981.19 |
| Draft acceptance (%) | 65.81 | 66.02 |
| Expert cache hits (%) | 75.37 | 75.14 |

Pair C was slower at 32 rows across all tasks. The pooled result retains
it. All 32 short probes passed. Nine of the 72 paired completions matched
token for token. Real generation can vary between processes and the CPU
fixture checks only its deterministic inputs.

Use the [stage 5 instructions](STAGE-5.md#reproduction) with this loop in
place of the build map and launch loop. Report and check all eight labels.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$names = "rows16a","rows32a","rows32b","rows16b","rows32c","rows16c","rows16d","rows32d"
foreach ($label in $names) {
    $env:STRATA_POLY_DOWN_ROWS = $label.Substring(4, 2)
    python -B "$scripts/measure.py" $label $newForkExe $config --tools $tools --more-ru --extra --expert-swaps 4 --draft-cache-boost 3 --max-vram-mib 11000
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
```

# Stage 17 | CPU thread count and expert swaps

On the Xeon E5-1650 v4, try **eight expert swaps and seven CPU threads**.
This increased mixed decode throughput from 62.99 to 65.99 tokens/s
(+4.76%) and Russian throughput from 67.97 to 71.15 (+4.69%). The
combination won three of four blocks. Python lost 1.09% and the long log
lost 1.33%. Doubling swaps alone on six threads lost 1.07%.

Use [profile.ps1](profile.ps1) with `-BudgetMiB 11000 -ExpertSwaps 8`
and set the engine's existing `--threads` value to `7`. Avoid duplicate
arguments. The default profile still emits four swaps and leaves CPU
threads to the host configuration. This experiment changes settings
on a single binary.

## Model

Columns show `--expert-swaps` / `--threads`. All runs used the regular
[stage 15 build](STAGE-15.md), 11,000 MiB, Cyrillic draft vocabulary,
explicit boost 3 and MTP 8 / 0.48. Every launch held
3,966 experts without growing the cache. After other CPU work overlapped
block C, we repeated the entire block in its original order with the
other jobs idle. The table uses A, B, D and the repeat of C. Excluding
C entirely gave +4.96% for 8 / 7 versus 4 / 6.

| Task | 4 / 6 | 8 / 6 | 4 / 7 | 8 / 7 | 8 / 6 vs 4 / 6 | 4 / 7 vs 4 / 6 | 8 / 7 vs 4 / 6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 62.99 | 62.31 | 64.78 | 65.99 | -1.07% | +2.84% | +4.76% |
| All Russian | 67.97 | 67.21 | 69.71 | 71.15 | -1.11% | +2.56% | +4.69% |
| B-tree | 72.44 | 72.08 | 74.65 | 75.74 | -0.50% | +3.05% | +4.56% |
| Story | 58.74 | 58.77 | 60.91 | 62.46 | +0.05% | +3.71% | +6.34% |
| Itinerary | 75.13 | 72.75 | 75.61 | 77.21 | -3.17% | +0.64% | +2.77% |
| Python | 66.37 | 61.03 | 68.14 | 65.64 | -8.03% | +2.67% | -1.09% |
| JSON | 47.13 | 51.94 | 49.30 | 54.05 | +10.22% | +4.62% | +14.69% |
| Long log | 67.44 | 62.44 | 68.38 | 66.54 | -7.41% | +1.40% | -1.33% |

| Change vs 4 / 6 | Block A | Block B | Block C | Block D | Identical IDs / 72 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 8 / 6 | -0.08% | -7.48% | -4.69% | +8.68% | 4 |
| 4 / 7 | +9.14% | -8.07% | +5.30% | +5.95% | 9 |
| 8 / 7 | +6.18% | -0.79% | +4.12% | +9.59% | 8 |

| Conditional effect | All | Russian | Wins / 4 |
| --- | ---: | ---: | ---: |
| 4 to 8 swaps, 6 threads | -1.07% | -1.11% | 1 |
| 4 to 8 swaps, 7 threads | +1.86% | +2.07% | 2 |
| 6 to 7 threads, 4 swaps | +2.84% | +2.56% | 3 |
| 6 to 7 threads, 8 swaps | +5.89% | +5.86% | 4 |

| Metric | 4 / 6 | 8 / 6 | 4 / 7 | 8 / 7 |
| --- | ---: | ---: | ---: | ---: |
| Tokens/s | 62.99 | 62.31 | 64.78 | 65.99 |
| Mean seconds for 18 requests | 66.59 | 67.41 | 64.89 | 64.03 |
| Short TTFT (ms) | 342.94 | 367.00 | 342.61 | 347.31 |
| First long TTFT (ms) | 3,673.51 | 3,739.43 | 3,682.53 | 3,688.85 |
| Cached long TTFT (ms) | 1,261.43 | 1,100.30 | 1,114.70 | 1,126.78 |
| Draft acceptance (%) | 70.12 | 70.76 | 70.23 | 69.96 |
| Expert cache hits (%) | 74.82 | 77.25 | 75.37 | 76.98 |


[288 requests](stage-17.csv) generated 55,296 measured tokens. Throughput
uses summed tokens and decode time. TTFT values are medians. Each setting
occupied each position once. Wins count mixed-suite blocks. All 64 probes passed.
Timing includes variation in the generated workloads.

## What changed between 4 / 6 and 8 / 7

| Task | Misses/tok before | After | Hit % before | After | Accepted % before | After | Speed | Time (ms) | Wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 102.15 | 93.40 | 74.82 | 76.98 | 70.12 | 69.96 | +4.76% | -142.3 | 53/72 |
| Russian | 81.66 | 73.34 | 78.47 | 80.71 | 77.84 | 77.72 | +4.69% | -124.0 | 28/36 |
| Python | 94.56 | 93.09 | 75.93 | 76.91 | 74.64 | 70.55 | -1.09% | +38.2 | 6/12 |
| JSON | 194.63 | 167.87 | 62.94 | 66.50 | 54.23 | 56.63 | +14.69% | -524.1 | 12/12 |
| Long | 78.75 | 79.39 | 79.19 | 79.61 | 77.55 | 74.11 | -1.33% | +4.4 | 7/12 |


Misses per generated token use reported lookups minus hits, including
speculative work. A miss need not equal a CPU execution. Time is the
mean difference in total request milliseconds, including prefill. Wins
count shorter complete answers. The [latency tool](latency.py) also
breaks out first-token effects.

JSON had the highest miss count and saved 524 ms per answer. All eight
pairs with identical output token IDs were JSON. On those alone, decode
speed rose 15.48%. Varying only swaps from four to eight improved JSON
by 10.22% at six threads and 9.63% at seven. This suite includes just
one JSON prompt. The cache and acceptance changes are correlations.

## CPU screening

The [CPU fixture](cpu_down_bench.cpp) accepts an optional thread count,
defaulting to six. The host is a Xeon E5-1650 v4 with six physical cores
and twelve logical processors. Seven threads were the best alternative
to six in this test, so they advanced to model testing.

[All 216 measurements](stage-17-cpu.csv) matched the six reference checksums.
Cells show median microseconds across six blocks, averaging the two weight
formats for each input size within a block. The sum column is the median
of each block's sum across all six cases. Lower is better.

| Threads | 1 row (us) | 3 rows (us) | 6 rows (us) | Sum, six calls (us) | Change vs 6 | Wins vs 6 / 6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 258.75 | 578.80 | 1055.93 | 3840.38 | +30.13% | 0 |
| 5 | 223.02 | 526.85 | 895.87 | 3294.72 | +11.64% | 1 |
| 6 | 203.91 | 451.38 | 824.92 | 2951.09 | +0.00% | - |
| 7 | 204.95 | 439.74 | 792.63 | 2851.77 | -3.37% | 4 |
| 8 | 194.92 | 464.60 | 769.63 | 2890.36 | -2.06% | 4 |
| 9 | 228.66 | 487.20 | 982.31 | 3461.12 | +17.28% | 2 |


## Reproduction

Use the [stage 15 setup](STAGE-15.md#reproduction) with `$regularExe`.
Link the [fixture](cpu_down_bench.cpp) in place of `main.cpp` as in
[stage 12](STAGE-12.md). Set `$bench` to that executable. Use an idle host
and an empty working directory. The benchmark's `--cpu-threads` flag
changes the engine arguments for a single run in memory.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$env:STRATA_POLY_DOWN_REUSE = "0"
$env:STRATA_POLY_SYNC_RANK = "0"
$env:STRATA_POLY_SWAP_PROFILE = "0"
$env:STRATA_POLY_ZERO_STAGED_Q8 = "0"
$env:STRATA_POLY_CPU_IQ8 = "1"
& $bench | Out-Null
foreach ($i in 0..5) {
    foreach ($offset in 0,1,5,2,4,3) {
        $t = 4 + (($i + $offset) % 6)
        & $bench $t | Set-Content -Encoding ascii "r$i-$t.csv"
        if ($LASTEXITCODE) { throw "CPU trial failed" }
    }
}
Remove-Item Env:STRATA_POLY_CPU_IQ8
$names = "s4t6A","s8t6A","s8t7A","s4t7A","s8t6B","s4t7B","s4t6B","s8t7B","s4t7C","s8t7C","s8t6C","s4t6C","s8t7D","s4t6D","s4t7D","s8t6D"
foreach ($label in $names) {
    $swaps = $label.Substring(1,1)
    $flags = @(& "$scripts/profile.ps1" -BudgetMiB 11000 -ExpertSwaps $swaps)
    $threads = $label.Substring(3,1)
    python -B "$scripts/measure.py" $label $regularExe $config --tools $tools --more-ru --cpu-threads $threads --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

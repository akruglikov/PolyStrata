# Stage 16 | Expert swaps and draft cache priority

Keep the [profile](profile.ps1) at four expert swaps and a draft
cache boost of three for this workload. With boost fixed at three,
disabling in-answer swaps reduced decode throughput from 61.96 to
43.55 tokens/s. On Russian prompts it fell from 67.05 to 38.50.
The Python task improved 3.06% with swaps disabled.

Columns show `--expert-swaps` / `--draft-cache-boost`. Percentages
on the first two tables use 4 / 3 as their reference. The conditional
comparisons change only one flag at a time. Wins count mixed-suite blocks.

| Task | 4 / 3 | 0 / 3 | 4 / 1 | 0 / 1 | 0 / 3 vs 4 / 3 | 4 / 1 vs 4 / 3 | 0 / 1 vs 4 / 3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 61.96 | 43.55 | 60.20 | 44.09 | -29.71% | -2.85% | -28.85% |
| All Russian | 67.05 | 38.50 | 64.54 | 38.96 | -42.58% | -3.74% | -41.89% |
| B-tree | 71.18 | 49.86 | 69.24 | 51.77 | -29.95% | -2.72% | -27.26% |
| Story | 58.93 | 32.45 | 56.81 | 31.88 | -44.95% | -3.61% | -45.90% |
| Itinerary | 72.85 | 36.98 | 69.25 | 38.00 | -49.24% | -4.94% | -47.84% |
| Python | 65.68 | 67.69 | 64.05 | 68.08 | +3.06% | -2.48% | +3.67% |
| JSON | 45.98 | 34.69 | 45.63 | 35.18 | -24.56% | -0.77% | -23.49% |
| Long log | 66.16 | 61.56 | 63.86 | 62.55 | -6.96% | -3.48% | -5.45% |

| Change vs 4 / 3 | Block A | Block B | Block C | Block D | Identical IDs / 72 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 / 3 | -32.09% | -27.32% | -31.12% | -28.07% | 4 |
| 4 / 1 | -1.66% | -8.66% | -1.79% | +0.77% | 8 |
| 0 / 1 | -30.30% | -27.55% | -29.92% | -27.54% | 6 |

| Conditional effect | All | Russian | Wins / 4 |
| --- | ---: | ---: | ---: |
| Disable swaps, boost 3 | -29.71% | -42.58% | 0 |
| Disable swaps, boost 1 | -26.76% | -39.63% | 0 |
| Reduce boost, swaps 4 | -2.85% | -3.74% | 1 |
| Reduce boost, swaps 0 | +1.23% | +1.20% | 3 |

| Metric | 4 / 3 | 0 / 3 | 4 / 1 | 0 / 1 |
| --- | ---: | ---: | ---: | ---: |
| Tokens/s | 61.96 | 43.55 | 60.20 | 44.09 |
| Mean seconds for 18 requests | 67.65 | 91.25 | 69.10 | 90.14 |
| Short TTFT (ms) | 358.57 | 371.71 | 348.41 | 363.80 |
| First long TTFT (ms) | 3,717.86 | 3,674.14 | 3,668.38 | 3,647.61 |
| Cached long TTFT (ms) | 1,303.91 | 1,328.19 | 1,251.13 | 1,296.39 |
| Draft acceptance (%) | 69.29 | 71.21 | 69.12 | 70.78 |
| Expert cache hits (%) | 75.18 | 46.43 | 75.48 | 47.10 |


Disabling swaps hurt mixed throughput in all eight comparisons with boost
held fixed. At boost three the expert cache hit rate fell from 75.18% to
46.43%, even with slightly higher draft acceptance. Zero disables the
background swaps during an answer. The engine may still move experts
between prompts. The smaller difference between boost values at four
swaps depends heavily on block B. Reducing boost slightly helped at zero
swaps. Both boosts were supplied explicitly.

## Method

One executable, the regular OFF build from [stage 15](STAGE-15.md),
ran all four combinations in four blocks on the same RTX 5060 Ti. Each
combination occupied each position once. The budget was 11,000 MiB,
with six CPU threads, Cyrillic draft vocabulary and MTP 8 / 0.48.
The initial cache held 3,966 experts at boost three and 3,972 at boost
one. No cache growth was logged. Long requests reused 3,593 tokens
after the first long prompt in each process.

[288 requests](stage-16.csv) generated 55,296 measured tokens.
Throughput uses summed tokens and decode time. TTFT values are medians.
All 64 probes passed. Few paired completions matched exactly, so the
numbers include any variation in generated workloads. These results
compare cache settings on the same engine and do not estimate a code gain.

See the [paired latency analysis](LATENCY.md) for time to the first token and full answer.

## Reproduction

Use the [stage 15 setup](STAGE-15.md#reproduction) with `$regularExe`.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$env:STRATA_POLY_DOWN_REUSE = "0"
$env:STRATA_POLY_SYNC_RANK = "0"
$env:STRATA_POLY_SWAP_PROFILE = "0"
$env:STRATA_POLY_ZERO_STAGED_Q8 = "0"
$names = "s4b3A","s0b3A","s0b1A","s4b1A","s0b3B","s4b1B","s4b3B","s0b1B","s4b1C","s0b1C","s0b3C","s4b3C","s0b1D","s4b3D","s4b1D","s0b3D"
foreach ($label in $names) {
    $flags = @(& "$scripts/profile.ps1" -BudgetMiB 11000)
    $flags[1] = $label.Substring(1,1)
    $flags[3] = $label.Substring(3,1)
    python -B "$scripts/measure.py" $label $regularExe $config --tools $tools --more-ru --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

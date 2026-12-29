# Stage 15 | Compiling out the runtime experiments

Keep the current build. The lean variant lost all four pairs on the
mixed and Russian suites. Its pooled decode speed fell 4.67% overall
and 5.70% on Russian prompts. Removing these switches did not close
the performance gap measured in [stage 14](STAGE-14.md).

| Task | Regular | Lean | Change | Pair A | Pair B | Pair C | Pair D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 63.03 | 60.09 | -4.67% | -5.22% | -0.46% | -3.41% | -9.39% |
| All Russian | 68.07 | 64.19 | -5.70% | -6.60% | -1.07% | -4.62% | -10.24% |
| B-tree | 73.55 | 67.47 | -8.28% | -8.84% | -5.20% | -8.29% | -10.64% |
| Story | 59.06 | 55.95 | -5.26% | -7.66% | -0.43% | -2.67% | -10.12% |
| Itinerary | 73.83 | 71.22 | -3.53% | -2.83% | +2.54% | -3.16% | -9.97% |
| Python | 66.92 | 62.77 | -6.21% | -6.10% | -5.84% | +1.09% | -13.28% |
| JSON | 47.16 | 45.33 | -3.89% | -5.99% | +3.09% | -5.77% | -6.67% |
| Long log | 66.77 | 66.11 | -0.99% | +1.17% | +1.87% | -0.60% | -6.51% |

| Metric | Regular | Lean |
| --- | ---: | ---: |
| Tokens/s | 63.03 | 60.09 |
| Mean seconds for 18 requests | 66.59 | 69.54 |
| Short TTFT (ms) | 351.21 | 353.82 |
| First long TTFT (ms) | 3,732.36 | 3,757.58 |
| Cached long TTFT (ms) | 1,285.13 | 1,247.80 |
| Draft acceptance (%) | 70.14 | 70.08 |
| Expert cache hits (%) | 75.46 | 75.33 |


The [144 measured requests](stage-15.csv) produced 27,648 tokens. Rates
use total generated tokens divided by total decode time. The TTFT rows
are medians. Each process started with 3,966 resident experts, an 11,000
MiB budget, the Cyrillic draft vocabulary, an MTP window of 8 and a
confidence threshold of 0.48. No cache growth was logged. All 32 probes
passed. Only 4 of 72 paired generations matched token for token. Changes
in generated workloads and system load limit attribution to the build.

## Reproduction

In a clean test checkout of [c50d43e](https://github.com/akruglikov/PolyStrata/commit/c50d43e4590ef63bb066a9b635d1ec49e4542181)
apply the [experimental patch](stage-15.patch) with
`git apply --unidiff-zero <path-to-stage-15.patch>`. Both variants share
the swap flag parser and skip reading profiling totals when disabled.
Build `strata-poly` twice with MSVC, Release, CUDA SM 120 and
`STRATA_PORTABLE=ON`, changing `-DSTRATA_POLY_5060_LEAN=OFF` (regular)
to `ON` (lean). Only the regular binary contained the six environment
variable names below and the swap profiling report string. The patch is
kept separate from the engine.

Use the [stage 5 setup](STAGE-5.md#reproduction) and set `$regularExe` and
`$leanExe` to the two executables. Set `$scripts` to `tools/poly5060`
and run in an empty directory using absolute paths.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$env:STRATA_POLY_DOWN_REUSE = "0"
$env:STRATA_POLY_SYNC_RANK = "0"
$env:STRATA_POLY_SWAP_PROFILE = "0"
$env:STRATA_POLY_ZERO_STAGED_Q8 = "0"
$names = "fullA","leanA","leanB","fullB","leanC","fullC","fullD","leanD"
foreach ($label in $names) {
    $flags = @(& "$scripts/profile.ps1" -BudgetMiB 11000)
    $exe = if ($label.StartsWith("lean")) { $leanExe } else { $regularExe }
    python -B "$scripts/measure.py" $label $exe $config --tools $tools --more-ru --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

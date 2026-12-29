# Stage 21 | Independent prompts at 12,500 MiB

The tuned fork reached **69.60 vs 62.63 tokens/s** on the new prompts
(+11.13%, four wins in four blocks). Russian throughput increased from
64.51 to 75.19 (+16.55%). Russian answers finished 422 ms earlier on
average, with almost unchanged time to first token. Throughput on the
long input fell 0.21%. Cached long answers took 42 ms longer on average.

Tuning the upstream build alone gave +7.94% overall and +14.75% on
Russian tasks. The Cyrillic vocabulary by itself helped Russian (+6.63%)
but had little net effect on this mix (+0.03%). With identical tuning
the fork led upstream by 2.96% overall, winning three blocks. The small
sample and different generated outputs limit attribution to engine code.

## Use the measured settings

From the fork root, read the existing Qwen4 configuration into PowerShell.
The [tuned profile](tuned.ps1) returns a complete argument list for this
RTX 5060 Ti and Xeon E5-1650 v4. It selects the Cyrillic draft vocabulary,
eight expert swaps, seven CPU threads, draft cache boost 3 and 12,500 MiB.
Use the returned arguments once, without appending the original arguments.
Keep experimental environment overrides unset.

```ps1
$original = (Get-Content -LiteralPath $config -Raw | ConvertFrom-Json).args
$engineArgs = @(& ./tools/poly5060/tuned.ps1 -EngineArgs $original)
```

The helper neither starts the model nor edits the configuration.
It requires at least 13,600 MiB free at the time of the check. For a
smaller budget see [stage 17](STAGE-17.md) and use `-BudgetMiB 11000`.
The previous [profile helper](profile.ps1) keeps its existing defaults.

## What changed

The [stage 20](STAGE-20.md) profile and baseline were selected before
these runs. The new [holdout suite](measure.py) replaces every measured
prompt. It covers sensor interpolation in Python, a Russian explanation
of sea breezes, library JSON records, inventory processing with 3,869
input tokens, a Russian short story and a photography study plan.
Warm-up and probes stay the same.

All four configurations use the same Qwen4 weights, greedy decoding, a
12,500 MiB budget, draft cache boost 3 and the automatic MTP threshold.
Numbers in the labels mean expert swap limit / CPU threads.

| Label | Engine | Draft vocabulary | Swaps / threads |
| --- | --- | --- | --- |
| Stock | upstream f40d2dc | default | 4 / 6 |
| Stock 8/7 | upstream f40d2dc | Cyrillic | 8 / 7 |
| Stock Cyrillic 4/6 | upstream f40d2dc | Cyrillic | 4 / 6 |
| Fork 8/7 | fork 780c5a733 | Cyrillic | 8 / 7 |

Each configuration ran once in every launch position. The four blocks
also balance which configuration immediately precedes each other one
within a block. The [288 measured requests](stage-21.csv) produced
55,296 tokens. Each process ran a warm-up, three passes over six prompts
and four separate correctness probes. All 64 probes passed.

## Decode throughput in tokens/s

| Task | Stock | Stock 8/7 | Stock Cyrillic 4/6 | Fork 8/7 | Stock 8/7 vs Stock | Stock Cyrillic 4/6 vs Stock | Fork 8/7 vs Stock |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 62.63 | 67.60 | 62.65 | 69.60 | +7.94% | +0.03% | +11.13% |
| All Russian | 64.51 | 74.03 | 68.79 | 75.19 | +14.75% | +6.63% | +16.55% |
| Sea breeze | 64.73 | 78.14 | 68.60 | 79.35 | +20.73% | +5.98% | +22.59% |
| Story | 61.73 | 68.83 | 66.66 | 70.04 | +11.51% | +7.99% | +13.46% |
| Photography | 67.34 | 75.76 | 71.28 | 76.82 | +12.51% | +5.85% | +14.08% |
| Python | 68.11 | 67.21 | 63.54 | 69.64 | -1.33% | -6.72% | +2.25% |
| JSON | 51.00 | 55.84 | 49.07 | 59.15 | +9.48% | -3.78% | +15.98% |
| Long records | 66.63 | 64.77 | 62.32 | 66.49 | -2.79% | -6.47% | -0.21% |

| Change vs Stock | Block A | Block B | Block C | Block D | Identical IDs / 72 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock 8/7 | +17.78% | +7.40% | +6.04% | +1.13% | 0 |
| Stock Cyrillic 4/6 | +7.01% | -11.69% | +4.77% | +2.77% | 1 |
| Fork 8/7 | +11.79% | +13.53% | +10.40% | +8.69% | 0 |

| Conditional effect | All | Russian | Wins / 4 |
| --- | ---: | ---: | ---: |
| Stock, full profile vs control | +7.94% | +14.75% | 4 |
| Stock, Cyrillic vs default at 4/6 | +0.03% | +6.63% | 3 |
| Stock with Cyrillic, 8/7 vs 4/6 | +7.91% | +7.61% | 3 |
| Fork vs stock, same 8/7 profile | +2.96% | +1.57% | 3 |

| Metric | Stock | Stock 8/7 | Stock Cyrillic 4/6 | Fork 8/7 |
| --- | ---: | ---: | ---: | ---: |
| Tokens/s | 62.63 | 67.60 | 62.65 | 69.60 |
| Mean seconds for 18 requests | 66.50 | 62.44 | 67.15 | 60.83 |
| Short TTFT (ms) | 328.22 | 331.35 | 321.04 | 328.10 |
| First long TTFT (ms) | 3,527.69 | 3,582.05 | 3,589.67 | 3,519.89 |
| Cached long TTFT (ms) | 1,230.40 | 1,268.62 | 1,209.53 | 1,224.28 |
| Draft acceptance (%) | 67.61 | 69.18 | 69.20 | 70.80 |
| Expert cache hits (%) | 79.31 | 79.92 | 79.00 | 80.24 |


Throughput is total tokens divided by total decode time. Russian combines
the sea breeze explanation, fiction and study plan. Times to first token (TTFT)
are medians. The 18-request time excludes startup, warm-up and probes.
The identical ID column counts exact matches for the full 192-token output at the
same block, prompt and repetition. Probes and token matches do not establish
general answer quality. Initial expert counts ranged from 4,442 to 4,715.
One process (fork87A) grew from 4,442 to 4,474. All launches reported
MTP window 8 and initial threshold 0.46.

The series paused between fastB and cyrB. The first run after the pause
was the slowest (53.48 tokens/s). All measurements remain in the tables.
Excluding the entire interrupted block B gives +10.32% overall and
+15.68% on Russian prompts for the tuned fork versus the control. At
equal settings the difference between builds becomes +2.02% and +1.54%.

Only the last row of the conditional comparison isolates the executable
change. The first compares the complete profile with the control. The
middle rows isolate the vocabulary at 4/6, then the joint effect of
swaps and threads with that vocabulary on the upstream build. The effects are
conditional and cannot be added.

## When generated tokens match

| Matched outputs | Pairs / 72 | Decode change | Russian pairs / 36 | Russian change |
| --- | ---: | ---: | ---: | ---: |
| Stock 8/7 vs Stock | 0 | n/a | 0 | n/a |
| Fork 8/7 vs Stock | 0 | n/a | 0 | n/a |
| Stock 8/7 vs stock Cyrillic 4/6 | 0 | n/a | 0 | n/a |
| Fork 8/7 vs Stock 8/7 | 2 | +8.27% | 0 | n/a |

This subset compares only requests whose entire output token sequence
matched. The mix of prompts in the subset can differ between comparisons.
It helps spot changes driven by different continuations, but should not
replace the full results.

## Waiting time

[Paired](latency.py) mean changes in elapsed milliseconds, measured from
request submission to receipt of each streamed token or to completion at
192 tokens. Negative numbers mean less waiting. The 32 and 64 columns
use direct timestamps within each 192-token request.

### Fork 8/7 minus Stock

| Task | Pairs | Decode change | First (ms) | 32 (ms) | 64 (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 72 | +11.13% | -8.4 | -32.0 | -88.7 | -315.3 | 60 |
| Russian | 36 | +16.55% | +0.7 | -44.5 | -118.0 | -421.6 | 34 |
| Python | 12 | +2.25% | -10.0 | -25.2 | -58.9 | -71.6 | 8 |
| JSON | 12 | +15.98% | -11.6 | -47.2 | -172.1 | -530.5 | 12 |
| Long first | 4 | +1.95% | -103.0 | -2.6 | +10.1 | -158.6 | 2 |
| Long cached | 8 | -1.27% | +4.8 | +21.6 | +73.9 | +42.0 | 4 |

### Stock 8/7 minus Stock

| Task | Pairs | Decode change | First (ms) | 32 (ms) | 64 (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 72 | +7.94% | -0.1 | -13.2 | -54.6 | -225.5 | 54 |
| Russian | 36 | +14.75% | -0.5 | -47.6 | -117.8 | -382.7 | 35 |
| Python | 12 | -1.33% | +1.0 | +20.3 | +4.3 | +38.9 | 5 |
| JSON | 12 | +9.48% | +5.4 | -7.7 | -45.9 | -320.6 | 11 |
| Long first | 4 | -0.68% | -66.5 | +1.5 | +4.5 | -46.4 | 1 |
| Long cached | 8 | -3.82% | +24.3 | +75.4 | +98.9 | +138.6 | 2 |

### Stock 8/7 minus Stock Cyrillic 4/6

| Task | Pairs | Decode change | First (ms) | 32 (ms) | 64 (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 72 | +7.91% | -37.0 | -38.4 | -73.2 | -261.6 | 45 |
| Russian | 36 | +7.61% | -37.8 | -48.1 | -82.5 | -235.1 | 23 |
| Python | 12 | +5.78% | -12.8 | +1.1 | -3.5 | -178.1 | 6 |
| JSON | 12 | +13.78% | +13.3 | -14.2 | -44.0 | -460.3 | 9 |
| Long first | 4 | +4.63% | -338.1 | -312.9 | -343.9 | -472.6 | 2 |
| Long cached | 8 | +3.60% | +5.2 | +46.5 | -44.7 | -102.5 | 5 |

### Fork 8/7 minus Stock 8/7

| Task | Pairs | Decode change | First (ms) | 32 (ms) | 64 (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 72 | +2.96% | -8.3 | -18.8 | -34.1 | -89.8 | 46 |
| Russian | 36 | +1.57% | +1.2 | +3.1 | -0.2 | -38.9 | 24 |
| Python | 12 | +3.62% | -11.0 | -45.5 | -63.2 | -110.5 | 7 |
| JSON | 12 | +5.94% | -17.0 | -39.4 | -126.3 | -209.9 | 8 |
| Long first | 4 | +2.66% | -36.6 | -4.1 | +5.6 | -112.2 | 3 |
| Long cached | 8 | +2.66% | -19.5 | -53.7 | -25.0 | -96.7 | 4 |

## Repeatability

[Prefix comparison](prefix.py) counts equal token IDs from the start,
up to 192 tokens. With the same label it compares all six unordered
pairs of launches across blocks, matching task and repetition. With
different labels it pairs runs within each block. These observations
share runs. They describe repeatability, not statistical significance
or semantic quality. `stock` is the control, `fast` is Stock 8/7 and
`fork87` is Fork 8/7.

### Original prompts from stage 20

| Comparison | All identical | Median prefix | Same first 32 | Russian identical | Median prefix | Same first 32 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| stock vs stock | 7/108 | 46 | 59/108 | 0/54 | 25 | 23/54 |
| fast vs fast | 6/108 | 36 | 58/108 | 0/54 | 46 | 32/54 |
| fork87 vs fork87 | 11/108 | 37 | 62/108 | 0/54 | 46 | 28/54 |
| stock vs fork87 | 5/72 | 30.5 | 36/72 | 0/36 | 24 | 14/36 |
| fast vs fork87 | 4/72 | 25.5 | 35/72 | 0/36 | 24 | 15/36 |

### Independent prompts from stage 21

| Comparison | All identical | Median prefix | Same first 32 | Russian identical | Median prefix | Same first 32 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| stock vs stock | 0/108 | 16 | 36/108 | 0/54 | 12 | 6/54 |
| fast vs fast | 0/108 | 16 | 28/108 | 0/54 | 5 | 4/54 |
| fork87 vs fork87 | 1/108 | 16 | 40/108 | 0/54 | 13 | 7/54 |
| stock vs fork87 | 0/72 | 16 | 21/72 | 0/36 | 3 | 5/36 |
| fast vs fork87 | 2/72 | 17.5 | 25/72 | 0/36 | 12.5 | 4/36 |

Run `python -B prefix.py . fast fork87` with the script path adjusted
to the directory containing the tool. Substitute `fast fast` to compare
the stock 8/7 build with itself. This requires the raw JSONL files from
a local reproduction. The public CSV contains timings and counters only.

## Reproduction

Use the [stage 5 setup](STAGE-5.md#reproduction). Set `$scripts` to
`tools/poly5060`, `$newStockExe` to the upstream f40d2dc CUDA Release
build and `$newForkExe` to the corresponding fork 780c5a733 build.
Use absolute paths and an empty output directory. The [profile](profile.ps1)
requires at least 13,600 MiB free before each process. The control keeps
the first six engine arguments from the profile to omit the vocabulary
override.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$env:STRATA_POLY_DOWN_REUSE = "0"
$env:STRATA_POLY_SYNC_RANK = "0"
$env:STRATA_POLY_SWAP_PROFILE = "0"
$env:STRATA_POLY_ZERO_STAGED_Q8 = "0"
$env:STRATA_POLY_MTP_CPU_SCALE = $null
$names = "stockA","fastA","fork87A","cyrA","fastB","cyrB","stockB","fork87B","cyrC","fork87C","fastC","stockC","fork87D","stockD","cyrD","fastD"
foreach ($label in $names) {
    $kind = $label.Substring(0, $label.Length-1)
    $tuned = $kind -in "fast","fork87"
    $threads = if ($tuned) { 7 } else { 6 }
    $swaps = if ($tuned) { 8 } else { 4 }
    $flags = @(& "$scripts/profile.ps1" -BudgetMiB 12500 -ExpertSwaps $swaps)
    if ($kind -eq "stock") { $flags = $flags[0..5] }
    $exe = if ($kind.StartsWith("fork")) { $newForkExe } else { $newStockExe }
    python -B "$scripts/measure.py" $label $exe $config --tools $tools --holdout --cpu-threads $threads --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

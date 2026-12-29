# Stage 20 | Combined profile at 12,500 MiB

On this RTX 5060 Ti, the fork with the Cyrillic draft vocabulary,
eight expert swaps and seven threads reached **69.84 vs 61.68 tokens/s**
(+13.23%). Russian prompts reached 73.77 vs 62.66 (+17.73%). A Russian
response finished 464 ms earlier on average over 36 pairs. The time
to first token changed little. Cached long prompts took 28 ms longer.

Most of the gain came from settings. Stock gained 12.05% with the same
profile. At identical settings the fork was 1.06% faster overall, winning
only two of four blocks. This is weak evidence of an engine improvement.
No Russian pair had completely identical generated tokens.

## What changed

All four configurations use the same Qwen4 weights, greedy decoding, a
12,500 MiB budget, draft cache boost 3 and the automatic MTP threshold.
Numbers in the labels mean expert swap limit / CPU threads.

| Label | Engine | Draft vocabulary | Swaps / threads |
| --- | --- | --- | --- |
| Stock | upstream f40d2dc | default | 4 / 6 |
| Stock 8/7 | upstream f40d2dc | Cyrillic | 8 / 7 |
| Fork 4/6 | fork 780c5a733 | Cyrillic | 4 / 6 |
| Fork 8/7 | fork 780c5a733 | Cyrillic | 8 / 7 |

Each configuration ran once in every launch position. The four blocks
also balance which configuration immediately precedes each other one
within a block. The [288 measured requests](stage-20.csv) produced
55,296 tokens. Each process ran a warm-up, three passes over six prompts
and four separate correctness probes. All 64 probes passed.

## Decode throughput in tokens/s

| Task | Stock | Stock 8/7 | Fork 4/6 | Fork 8/7 | Stock 8/7 vs Stock | Fork 4/6 vs Stock | Fork 8/7 vs Stock |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 61.68 | 69.11 | 65.49 | 69.84 | +12.05% | +6.17% | +13.23% |
| All Russian | 62.66 | 72.48 | 69.23 | 73.77 | +15.67% | +10.49% | +17.73% |
| B-tree | 66.22 | 77.58 | 74.04 | 79.54 | +17.16% | +11.80% | +20.11% |
| Story | 55.51 | 63.57 | 59.93 | 64.72 | +14.53% | +7.98% | +16.61% |
| Itinerary | 67.74 | 78.30 | 76.09 | 79.08 | +15.59% | +12.33% | +16.75% |
| Python | 68.44 | 70.45 | 71.97 | 70.85 | +2.93% | +5.15% | +3.52% |
| JSON | 49.46 | 57.78 | 50.13 | 59.67 | +16.84% | +1.37% | +20.65% |
| Long log | 68.68 | 71.84 | 69.25 | 69.61 | +4.61% | +0.84% | +1.36% |

| Change vs Stock | Block A | Block B | Block C | Block D | Identical IDs / 72 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock 8/7 | +11.11% | +8.54% | +17.79% | +11.23% | 6 |
| Fork 4/6 | +9.45% | +3.47% | +4.38% | +7.39% | 5 |
| Fork 8/7 | +11.08% | +12.58% | +15.65% | +13.85% | 5 |

| Conditional effect | All | Russian | Wins / 4 |
| --- | ---: | ---: | ---: |
| Stock, full profile vs control | +12.05% | +15.67% | 4 |
| Fork, 8/7 vs 4/6 | +6.65% | +6.56% | 4 |
| Fork vs stock, same 8/7 profile | +1.06% | +1.78% | 2 |

| Metric | Stock | Stock 8/7 | Fork 4/6 | Fork 8/7 |
| --- | ---: | ---: | ---: | ---: |
| Tokens/s | 61.68 | 69.11 | 65.49 | 69.84 |
| Mean seconds for 18 requests | 67.50 | 61.48 | 64.19 | 60.84 |
| Short TTFT (ms) | 335.57 | 336.49 | 339.20 | 333.06 |
| First long TTFT (ms) | 3,559.72 | 3,562.49 | 3,614.34 | 3,566.74 |
| Cached long TTFT (ms) | 1,256.30 | 1,266.32 | 1,227.63 | 1,223.12 |
| Draft acceptance (%) | 65.80 | 71.08 | 69.07 | 70.34 |
| Expert cache hits (%) | 79.85 | 81.42 | 79.67 | 80.75 |


Throughput is total tokens divided by total decode time. Russian combines
the B-tree explanation, fiction and itinerary. Times to first token (TTFT)
are medians. The 18-request time excludes startup, warm-up and probes.
Identical IDs counts exact matches for the full 192-token output at the
same block, prompt and repetition. Probes and token matches do not establish
general answer quality. Initial cache sizes varied from 4,410 to 4,537
experts. One launch (fork46B) grew from 4,442 to 4,475. All started at
MTP window 8 and threshold 0.46 except fork87C at 0.47. The different
cache sizes can mask a small effect of the executable.

Only the last row of the conditional comparison isolates the executable
change. The first compares the complete profile with the control. The
second varies swaps and threads together on the fork. The effects are
conditional and cannot be added.

## When generated tokens match

| Matched outputs | Pairs / 72 | Decode change | Russian pairs / 36 | Russian change |
| --- | ---: | ---: | ---: | ---: |
| Stock 8/7 vs Stock | 6 | +18.91% | 0 | n/a |
| Fork 8/7 vs Stock | 5 | +27.06% | 0 | n/a |
| Fork 8/7 vs Fork 4/6 | 6 | +11.44% | 0 | n/a |
| Fork 8/7 vs Stock 8/7 | 4 | +1.84% | 0 | n/a |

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
| All | 72 | +13.23% | -6.2 | -67.0 | -127.3 | -369.7 | 63 |
| Russian | 36 | +17.73% | -2.3 | -108.9 | -198.3 | -463.6 | 36 |
| Python | 12 | +3.52% | -9.2 | -17.3 | -20.1 | -104.7 | 9 |
| JSON | 12 | +20.65% | -1.7 | -51.4 | -136.7 | -665.8 | 12 |
| Long first | 4 | +6.86% | -40.6 | -63.4 | -76.7 | -226.7 | 2 |
| Long cached | 8 | -1.36% | -9.1 | +22.2 | +20.3 | +28.0 | 4 |

### Stock 8/7 minus Stock

| Task | Pairs | Decode change | First (ms) | 32 (ms) | 64 (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 72 | +12.05% | +0.2 | -56.9 | -99.8 | -334.4 | 63 |
| Russian | 36 | +15.67% | +4.9 | -96.2 | -165.5 | -410.3 | 35 |
| Python | 12 | +2.93% | -2.3 | +7.0 | +31.6 | -82.2 | 9 |
| JSON | 12 | +16.84% | +10.1 | -19.5 | -90.6 | -549.3 | 12 |
| Long first | 4 | +5.99% | -49.1 | -67.5 | -63.1 | -213.0 | 3 |
| Long cached | 8 | +3.88% | -7.1 | -26.1 | -33.3 | -109.9 | 4 |

### Fork 8/7 minus Fork 4/6

| Task | Pairs | Decode change | First (ms) | 32 (ms) | 64 (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 72 | +6.65% | -3.7 | -10.1 | -38.7 | -186.2 | 56 |
| Russian | 36 | +6.56% | -2.4 | -11.0 | -53.0 | -172.7 | 33 |
| Python | 12 | -1.55% | -8.9 | +7.6 | +19.7 | +33.0 | 5 |
| JSON | 12 | +19.02% | -2.8 | -56.8 | -123.9 | -614.6 | 12 |
| Long first | 4 | +8.05% | -32.9 | -49.2 | -53.0 | -252.8 | 4 |
| Long cached | 8 | -3.22% | +11.7 | +57.1 | +72.7 | +100.2 | 2 |

### Fork 8/7 minus Stock 8/7

| Task | Pairs | Decode change | First (ms) | 32 (ms) | 64 (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 72 | +1.06% | -6.4 | -10.1 | -27.5 | -35.3 | 45 |
| Russian | 36 | +1.78% | -7.2 | -12.6 | -32.9 | -53.3 | 23 |
| Python | 12 | +0.58% | -6.8 | -24.4 | -51.7 | -22.4 | 7 |
| JSON | 12 | +3.26% | -11.8 | -31.8 | -46.1 | -116.5 | 9 |
| Long first | 4 | +0.82% | +8.5 | +4.1 | -13.6 | -13.8 | 3 |
| Long cached | 8 | -5.05% | -2.0 | +48.3 | +53.5 | +137.8 | 3 |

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
$names = "stockA","fastA","fork87A","fork46A","fastB","fork46B","stockB","fork87B","fork46C","fork87C","fastC","stockC","fork87D","stockD","fork46D","fastD"
foreach ($label in $names) {
    $kind = $label.Substring(0, $label.Length-1)
    $tuned = $kind -in "fast","fork87"
    $threads = if ($tuned) { 7 } else { 6 }
    $swaps = if ($tuned) { 8 } else { 4 }
    $flags = @(& "$scripts/profile.ps1" -BudgetMiB 12500 -ExpertSwaps $swaps)
    if ($kind -eq "stock") { $flags = $flags[0..5] }
    $exe = if ($kind.StartsWith("fork")) { $newForkExe } else { $newStockExe }
    python -B "$scripts/measure.py" $label $exe $config --tools $tools --more-ru --cpu-threads $threads --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

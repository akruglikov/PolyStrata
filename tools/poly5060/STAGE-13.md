# Stage 13 | Q4_0 draft head with the Cyrillic list

**Keep the indexed Cyrillic draft head on this setup.** Q4_0 averaged
53.95 vs 54.65 tokens/s (−1.27%), with two wins in four pairs. Russian
throughput fell 0.60%. The difference is small relative to run variability.

[Request data](stage-13.csv) · [Vocabulary experiment](STAGE-11.md) · [Engine](https://github.com/akruglikov/PolyStrata/commit/bdce44d4af25db88c25dec0721aeb991839f95dc)

## Comparison

On 29 December 2026 the same binary ran eight times on the RTX 5060 Ti.
Only `--draft-head-q4` varied. Both modes used 58,963 vocabulary rows for
MTP and the full target weights for verification. The indexed path used a
0.22 MiB index into existing weights. Q4_0 allocated a 64.8 MiB packed copy
for draft predictions. The 94.5 MiB figure in the engine log describes the
size of the equivalent native rows, which the indexed path reads in place.

All launches used 11,000 MiB, MTP window 8, threshold 0.48 and the
default CPU and swap algorithms with four swaps and draft cache boost 3.
The indexed head started with 3,966 cached experts. The packed variant
started with 3,928 in A and 3,932 in B–D. No cache growth was reported.

Each letter denotes adjacent processes. Decode rates use total tokens over
summed decode time. TTFT is median time to first token. Percentages use
unrounded values. Each launch measured 18 requests of 192 tokens after
warmup, for 27,648 measured tokens in total.

| Task | Indexed | Q4_0 | Change | Pair A | Pair B | Pair C | Pair D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 54.65 | 53.95 | -1.27% | +12.02% | -9.64% | +0.39% | -6.49% |
| All Russian | 58.46 | 58.11 | -0.60% | +12.06% | -9.97% | +3.01% | -6.18% |
| B-tree | 63.85 | 63.50 | -0.55% | +6.54% | -12.11% | +4.56% | -0.78% |
| Story | 50.04 | 50.08 | +0.08% | +16.71% | -10.20% | +6.26% | -9.96% |
| Itinerary | 63.82 | 62.86 | -1.50% | +12.11% | -7.57% | -2.46% | -6.69% |
| Python | 60.21 | 57.65 | -4.25% | -1.18% | -12.64% | -4.67% | +1.83% |
| JSON | 40.40 | 40.28 | -0.28% | +21.48% | -8.94% | -2.39% | -8.50% |
| Long log | 58.42 | 57.43 | -1.70% | +12.28% | -6.48% | +1.52% | -11.83% |

| Metric | Indexed | Q4_0 |
| --- | ---: | ---: |
| Tokens/s | 54.65 | 53.95 |
| Mean seconds for 18 requests | 76.04 | 76.99 |
| Short TTFT (ms) | 392.52 | 395.04 |
| First long TTFT (ms) | 3,838.06 | 3,971.27 |
| Cached long TTFT (ms) | 1,361.33 | 1,324.99 |
| Draft acceptance (%) | 69.57 | 69.61 |
| Expert cache hits (%) | 75.35 | 74.79 |

Draft acceptance changed by only 0.04 percentage points and expert
cache hits fell by 0.56 points. Python lost 4.25%. The first pair favored
Q4_0 by 12.02% overall, while the second favored the indexed head.
Use within-pair comparisons because throughput varied over time.

All 32 short probes passed. Only 8/72 pairs of full completions
matched exactly. The tests do not establish equivalent answer quality.

## Reproduction

Use the [stage 5 setup](STAGE-5.md#reproduction) with this fork. The service
model stayed unloaded. Each launch required 12,100 MiB of free VRAM.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$env:STRATA_POLY_DOWN_REUSE = "0"
$vocab = (Resolve-Path "$repo/terminal/data/draft_vocab_cyrillic.bin").Path
$names = "baseA","packA","packB","baseB","packC","baseC","baseD","packD"
foreach ($label in $names) {
    $flags = @("--expert-swaps", "4", "--draft-cache-boost", "3", "--max-vram-mib", "11000", "--draft-vocab-file", $vocab)
    if ($label.StartsWith("pack")) { $flags += "--draft-head-q4" }
    python -B "$scripts/measure.py" $label $newForkExe $config --tools $tools --more-ru --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

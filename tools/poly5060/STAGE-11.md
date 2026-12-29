# Stage 11 | Cyrillic draft vocabulary at 12,500 MiB

**Russian tasks reached 73.10 vs 61.58 tokens/s (+18.71%).** The Cyrillic
list won on all three Russian prompts in each of four pairs. Across the
whole workload, decode rose from 59.37 to 66.05 tokens/s (+11.26%).
Use this setting for Russian-heavy work. The long log lost 4.05%.

[Request data](stage-11.csv) · [Previous vocabulary test](STAGE-4.md) · [VRAM budget](STAGE-10.md)

## Conditions and results

Eight fresh launches on 29 December 2026 used the [stage 9 engine](STAGE-9.md)
with standard ranking, 16-row CPU tasks, four swaps and draft cache boost 3.
The only argument varied was `--draft-vocab-file`. All four Cyrillic runs
confirmed 58,963 of 248,320 rows for the indexed draft head. The target
output weights were unchanged. MTP window was 8. Available VRAM varied.

| Pair | Standard experts at load | Cyrillic experts at load | Initial threshold (standard / Cyrillic) |
| --- | ---: | ---: | ---: |
| A | 4,474 | 4,283 | 0.46 / 0.47 |
| B | 4,505 | 4,379 | 0.46 / 0.47 |
| C | 4,505 | 4,505 | 0.46 / 0.46 |
| D | 4,314 | 4,505 | 0.47 / 0.46 |

In B the Cyrillic cache grew to 4,411 experts. In D the standard cache
grew to 4,381. A separate CPU build and fixture checks ran during the
loading phases of pair B. In C both launches had the same starting cache
and threshold with no reported growth.

Each launch produced 18 measured completions of 192 tokens across six tasks.
Each letter denotes two adjacent launches in the order shown below.
Decode speed is total tokens divided by summed decode time. TTFT is the
median time to first token. Percentages use unrounded values.

| Task | Standard | Cyrillic | Change | Pair A | Pair B | Pair C | Pair D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 59.37 | 66.05 | +11.26% | +15.60% | +8.74% | +13.16% | +7.25% |
| All Russian | 61.58 | 73.10 | +18.71% | +22.88% | +16.73% | +18.52% | +16.71% |
| B-tree | 63.01 | 78.75 | +24.98% | +19.88% | +20.45% | +21.31% | +37.11% |
| Story | 56.95 | 62.66 | +10.03% | +12.30% | +10.66% | +15.65% | +1.69% |
| Itinerary | 65.43 | 80.78 | +23.46% | +39.33% | +20.79% | +19.39% | +13.92% |
| Python | 70.11 | 74.70 | +6.54% | +2.62% | +2.91% | +15.97% | +5.22% |
| JSON | 43.00 | 47.73 | +11.00% | +49.65% | -9.97% | +6.53% | -3.97% |
| Long log | 67.41 | 64.68 | -4.05% | -27.97% | +21.98% | +4.14% | -3.27% |

| Metric | Standard | Cyrillic |
| --- | ---: | ---: |
| Tokens/s | 59.37 | 66.05 |
| Mean seconds for 18 requests | 69.40 | 63.66 |
| Short TTFT (ms) | 330.01 | 315.51 |
| First long TTFT (ms) | 3,557.39 | 3,535.16 |
| Cached long TTFT (ms) | 1,229.31 | 1,297.70 |
| Draft acceptance (%) | 65.52 | 69.60 |
| Expert cache hits (%) | 78.91 | 78.95 |

Russian draft acceptance rose from 65.33% to 77.70%. The JSON result
varied strongly across pairs. Cached long TTFT also worsened. Differences
in model output, background load and available memory limit precision.
Percentages from separate stages should not be added together.

All 32 short probes passed. Only 6 of 72 paired completions had identical
token sequences. No broader quality comparison was performed. The first attempt stopped on a relative vocabulary path
before the first pair completed. The entire series restarted with an
absolute path. Only the complete series is included.

## Reproduction

Use the [stage 5 setup](STAGE-5.md#reproduction) with `$repo` pointing to
the checkout. Start each process with at least 13,600 MiB free on the GPU.
The installed service model stayed unloaded.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$vocab = (Resolve-Path "$repo/terminal/data/draft_vocab_cyrillic.bin").Path
$names = "stdA","cyrA","cyrB","stdB","cyrC","stdC","stdD","cyrD"
foreach ($label in $names) {
    $flags = @("--expert-swaps", "4", "--draft-cache-boost", "3", "--max-vram-mib", "12500")
    if ($label.StartsWith("cyr")) { $flags += @("--draft-vocab-file", $vocab) }
    python -B "$scripts/measure.py" $label $newForkExe $config --tools $tools --more-ru --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

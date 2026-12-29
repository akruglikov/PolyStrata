# Stage 10 | VRAM budget on the RTX 5060 Ti 16 GB

**12,500 MiB reached 65.98 tokens/s vs 61.46 at 11,000 MiB (+7.35%).**
Three of four pairs favored the higher budget. The three Russian tasks
averaged 67.18 vs 64.14 (+4.75%). This is a runtime setting. No engine
code or installed service configuration changed in this comparison.

[Request data](stage-10.csv) · [Engine](https://github.com/akruglikov/PolyStrata/commit/0aacf2bae68547c6ba93a8e8749ddfb76f90a68d)

## Conditions and results

Eight fresh launches on 29 December 2026 used the same binary, model,
six tasks, expert profile and [stage 9 settings](STAGE-9.md#end-to-end-test).
The only argument varied was `--max-vram-mib`. The higher ceiling loaded
4,602 experts instead of 3,966 and changed the engine's initial MTP
threshold from 0.48 to 0.46. Both used MTP window 8, standard draft
vocabulary, default ranking and 16-row CPU tasks. No cache growth was
reported. A larger cache and a different threshold can both affect speed.

The 144 requests generated 27,648 measured tokens. Each letter compares
adjacent launches. Decode throughput uses total tokens over summed decode
time. TTFT is median time to first token. All differences use unrounded rates.

| Task | 11000 MiB | 12500 MiB | Change | Pair A | Pair B | Pair C | Pair D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 61.46 | 65.98 | +7.35% | +9.94% | +21.03% | +4.59% | -4.24% |
| All Russian | 64.14 | 67.18 | +4.75% | +6.75% | +13.17% | +2.77% | -2.77% |
| B-tree | 66.95 | 66.65 | -0.45% | +8.23% | +10.52% | +4.86% | -19.12% |
| Story | 57.80 | 61.05 | +5.62% | +6.97% | +15.26% | -4.18% | +5.69% |
| Itinerary | 68.79 | 75.37 | +9.56% | +5.01% | +13.37% | +10.04% | +9.86% |
| Python | 64.04 | 67.21 | +4.95% | +17.21% | +34.37% | +13.91% | -27.78% |
| JSON | 48.18 | 54.63 | +13.39% | +9.68% | +31.33% | +4.97% | +8.65% |
| Long log | 69.09 | 76.34 | +10.49% | +13.55% | +19.23% | +1.46% | +7.85% |

| Metric | 11000 MiB | 12500 MiB |
| --- | ---: | ---: |
| Tokens/s | 61.46 | 65.98 |
| Mean seconds for 18 requests | 67.24 | 62.67 |
| Short TTFT (ms) | 329.76 | 304.25 |
| First long TTFT (ms) | 3,678.55 | 3,471.84 |
| Cached long TTFT (ms) | 1,004.67 | 983.52 |
| Draft acceptance (%) | 66.33 | 66.71 |
| Expert cache hits (%) | 75.36 | 80.38 |

JSON, the long log and itinerary improved in all four pairs. Pair D lost
4.24% overall, with the largest declines on Python and B-tree. Results
include all runs. All 32 short probes passed and 9/72 paired completions
matched exactly. Different completions can change timing.

## Reproduction

Use the [stage 5 setup](STAGE-5.md#reproduction) and the following loop.
The service model was unloaded. The launcher required free VRAM of at
least the selected budget plus 1,100 MiB before starting each process.
Allow for other GPU workloads when choosing a budget.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$names = "lowA","highA","highB","lowB","highC","lowC","lowD","highD"
foreach ($label in $names) {
    $cap = if ($label.StartsWith("high")) { 12500 } else { 11000 }
    python -B "$scripts/measure.py" $label $newForkExe $config --tools $tools --more-ru --extra --expert-swaps 4 --draft-cache-boost 3 --max-vram-mib $cap
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

# Stage 14 | Stock and fork with the same profile

**The fastest of the three was stock PolyStrata with the Cyrillic profile.**
It averaged 61.28 vs 56.85 tokens/s (+7.79%) and won all six blocks. On
Russian tasks it reached 65.93 vs 58.93 (+11.87%). With identical settings,
the fork averaged 59.39 tokens/s, 3.08% below profiled stock. Two of six
blocks favored the fork. These comparisons do not isolate a cause for the gap.

[Request data](stage-14.csv) · [PowerShell profile](profile.ps1) · [Stock f40d2dc](https://github.com/simplexai-labs/PolyStrata/commit/f40d2dc4824e2ecbf862a7be74ade38bdad4aee4) · [Fork bdce44d](https://github.com/akruglikov/PolyStrata/commit/bdce44d4af25db88c25dec0721aeb991839f95dc)

## Use the profile

From the fork root, get the engine arguments in PowerShell. The script
checks currently free GPU memory and resolves the vocabulary file to an
absolute path. It emits arguments only. It leaves the service, installed
configuration and model files untouched.

```powershell
$flags = @(& ./tools/poly5060/profile.ps1 -BudgetMiB 11000)
```

Append `@flags` when launching the engine with the existing Qwen4 model
arguments. Avoid duplicate options. The tested 11,000 MiB setting needs
at least 12,100 MiB free at launch. For the [higher budget](STAGE-10.md),
use `-BudgetMiB 12500` (the script default), with 13,600 MiB free. The
check is a snapshot. Other GPU workloads can change the available memory.
`-Gpu` selects the board to query and defaults to index 0. The engine
itself must target the same GPU.

## Comparison

The machine and model are described in [stage 5](STAGE-5.md). The installed
service model remained unloaded. All three groups used four swaps, draft cache
boost 3, a budget of 11,000 MiB and the same expert profile on 29 December
2026. Every launch confirmed 3,966 resident experts, MTP window 8, threshold
0.48 and no expert cache growth. The fork experiments were disabled.

- **Stock** used the upstream binary and its standard draft vocabulary.
- **Stock + profile** added the 58,963-row indexed Cyrillic list.
- **Fork + profile** used the same arguments with the fork binary.

Each of six blocks had all three modes, covering every possible launch
order once. Each process measured 18 requests of 192 tokens, for a total
of 324 requests and 62,208 tokens. Decode throughput divides total tokens
by total decode time. TTFT is median time to first token. Deltas use
unrounded rates.

| Task | Stock | Stock + profile | Fork + profile | Profile on stock | Fork vs profiled stock | Combined vs stock |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 56.85 | 61.28 | 59.39 | +7.79% | -3.08% | +4.47% |
| All Russian | 58.93 | 65.93 | 64.20 | +11.87% | -2.62% | +8.93% |
| B-tree | 62.42 | 71.26 | 68.76 | +14.16% | -3.51% | +10.16% |
| Story | 52.39 | 57.01 | 55.80 | +8.81% | -2.12% | +6.50% |
| Itinerary | 63.30 | 71.79 | 70.10 | +13.41% | -2.36% | +10.74% |
| Python | 62.55 | 63.97 | 61.70 | +2.27% | -3.54% | -1.35% |
| JSON | 43.42 | 46.11 | 44.91 | +6.21% | -2.61% | +3.44% |
| Long log | 64.03 | 66.27 | 63.19 | +3.49% | -4.64% | -1.31% |

| Block | Stock | Stock + profile | Fork + profile | Profile on stock | Fork vs profiled stock | Combined vs stock |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 52.81 | 55.25 | 56.57 | +4.61% | +2.39% | +7.12% |
| B | 56.35 | 62.02 | 54.69 | +10.06% | -11.82% | -2.95% |
| C | 59.69 | 61.01 | 61.45 | +2.21% | +0.72% | +2.95% |
| D | 57.56 | 61.00 | 58.63 | +5.97% | -3.88% | +1.85% |
| E | 56.94 | 62.93 | 60.92 | +10.52% | -3.19% | +7.00% |
| F | 58.23 | 66.60 | 65.26 | +14.37% | -2.02% | +12.06% |

| Metric | Stock | Stock + profile | Fork + profile |
| --- | ---: | ---: | ---: |
| Tokens/s | 56.85 | 61.28 | 59.39 |
| Mean seconds for 18 requests | 72.76 | 68.26 | 70.20 |
| Short TTFT (ms) | 361.78 | 355.37 | 365.14 |
| First long TTFT (ms) | 3,698.68 | 3,747.73 | 3,782.03 |
| Cached long TTFT (ms) | 1,282.70 | 1,273.98 | 1,280.12 |
| Draft acceptance (%) | 66.24 | 69.94 | 69.47 |
| Expert cache hits (%) | 75.46 | 75.58 | 75.31 |

All 72 short probes passed. Of 108 paired completions, 11 matched token
for token across the two stock configurations, 9 across the two profiled
binaries and 14 across stock and the profiled fork. Generated text and
background activity can influence speed. The probes give limited coverage
of answer quality. The throughput gains here should not be added to those
from changing VRAM budgets in separate experiments.

See the [paired latency analysis](LATENCY.md) for time to the first token and full answer.

## Reproduction

Follow the [stage 5 setup](STAGE-5.md#reproduction) using the builds linked
above. Run in an empty directory. Set `$scripts` to this checkout's
`tools/poly5060` directory.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$env:STRATA_POLY_DOWN_REUSE = "0"
$names = "stockA","tunedA","forkA","forkB","tunedB","stockB","tunedC","forkC","stockC","stockD","forkD","tunedD","forkE","stockE","tunedE","tunedF","stockF","forkF"
foreach ($label in $names) {
    $flags = @(& "$scripts/profile.ps1" -BudgetMiB 11000)
    if ($label.StartsWith("stock")) { $flags = $flags[0..5] }
    $exe = if ($label.StartsWith("fork")) { $newForkExe } else { $newStockExe }
    python -B "$scripts/measure.py" $label $exe $config --tools $tools --more-ru --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

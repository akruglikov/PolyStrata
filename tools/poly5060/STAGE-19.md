# Stage 19 | Qwen4 MTP confidence and CPU spill

Keep the automatic threshold. Lowering the initial threshold from
0.48 to 0.35 cut draft acceptance from 69.68% to 66.69%. Throughput
fell 1.28% on the mixed suite and 2.46% on Russian prompts.
Two of four blocks favored each variant.

The [engine](../../engine/src/poly/main.cpp) computes the initial
MTP confidence threshold from the fraction of experts outside VRAM.
`STRATA_POLY_MTP_CPU_SCALE` overrides that multiplier on Qwen4. The
existing parser clamps it to [1.0, 1.5]. With the variable unset the
automatic calculation is unchanged. Both runs use the same executable.
The automatic initial threshold was 0.48. Setting 1.0 lowered it to
0.35, allowing longer speculative chains. Measured cost and acceptance
still affect stopping. The target verifier is unchanged.

| Task | Auto | Scale 1.0 | Change | Pair A | Pair B | Pair C | Pair D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 64.68 | 63.86 | -1.28% | +1.85% | -5.12% | +3.87% | -5.14% |
| All Russian | 69.81 | 68.10 | -2.46% | +1.13% | -5.81% | +1.44% | -6.06% |
| B-tree | 73.63 | 71.66 | -2.67% | -4.47% | -1.56% | -1.37% | -3.36% |
| Story | 61.30 | 58.76 | -4.15% | +0.72% | -8.83% | +1.28% | -8.97% |
| Itinerary | 76.48 | 76.45 | -0.03% | +7.94% | -6.34% | +4.62% | -5.13% |
| Python | 67.76 | 66.45 | -1.93% | +2.19% | -3.60% | +5.39% | -10.81% |
| JSON | 47.92 | 48.84 | +1.92% | +2.60% | -3.35% | +9.47% | -0.34% |
| Long log | 70.62 | 69.54 | -1.53% | +2.57% | -7.14% | +2.00% | -3.09% |

| Metric | Auto | Scale 1.0 |
| --- | ---: | ---: |
| Tokens/s | 64.68 | 63.86 |
| Mean seconds for 18 requests | 64.97 | 65.51 |
| Short TTFT (ms) | 336.00 | 347.91 |
| First long TTFT (ms) | 3,682.65 | 3,671.64 |
| Cached long TTFT (ms) | 1,253.20 | 1,051.45 |
| Draft acceptance (%) | 69.68 | 66.69 |
| Expert cache hits (%) | 75.02 | 75.13 |


[144 requests](stage-19.csv) generated 27,648 measured tokens. Each
process used 11,000 MiB, six CPU threads, four swaps, boost 3, Cyrillic
draft vocabulary and MTP window 8. All eight launches held 3,966 experts without cache growth.
Rates use summed tokens and decode time. TTFTs are medians.
All 32 probes passed. Seven of 72 completions matched exactly.

## Measured latency

| Task | Pairs | Decode change | First (ms) | 32 (ms) | 64 (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 72 | -1.28% | -8.3 | -4.5 | -3.2 | +30.1 | 31 |
| Russian | 36 | -2.46% | +4.4 | +20.3 | +33.1 | +73.5 | 12 |
| Python | 12 | -1.93% | +5.6 | -12.7 | -15.8 | +61.2 | 5 |
| JSON | 12 | +1.92% | +11.1 | +23.0 | -2.7 | -64.1 | 8 |
| Long first | 4 | -2.63% | -1.1 | -4.8 | +12.2 | +71.8 | 2 |
| Long cached | 8 | -0.97% | -119.5 | -144.7 | -155.9 | -91.7 | 4 |

[Paired differences](latency.py) use scale 1.0 minus automatic. A
positive time means more waiting. The client records elapsed times at
the first, 32nd and 64th streamed tokens and at request completion.
These intermediate timestamps come from 192-token requests. They do
not measure separate runs with shorter generation limits. Wins count
requests with lower total latency.

## Reproduction

Use the [stage 5 setup](STAGE-5.md#reproduction). Set `$scripts` to
`tools/poly5060` and `$exe` to this stage's CUDA Release build. Run from
an empty directory with absolute paths.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$env:STRATA_POLY_DOWN_REUSE = "0"
$env:STRATA_POLY_SYNC_RANK = "0"
$env:STRATA_POLY_SWAP_PROFILE = "0"
$env:STRATA_POLY_ZERO_STAGED_Q8 = "0"
$names = "autoA","lowA","lowB","autoB","lowC","autoC","autoD","lowD"
foreach ($label in $names) {
    $flags = @(& "$scripts/profile.ps1" -BudgetMiB 11000)
    $env:STRATA_POLY_MTP_CPU_SCALE = if ($label.StartsWith("low")) { "1.0" } else { $null }
    python -B "$scripts/measure.py" $label $exe $config --tools $tools --more-ru --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
$env:STRATA_POLY_MTP_CPU_SCALE = $null
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

# Stage 18 | Cyrillic draft vocabulary with code tokens

Keep the bundled Cyrillic list. Throughput changed from 65.18 to
65.43 tokens/s (+0.39%), within the variation across pairs. Python
gained 2.51% and JSON gained 1.34%, while Russian lost 0.41%.
Overall draft acceptance fell from 70.23% to 69.46%.

The [generator](mixed_vocab.py) starts with all 58,963 entries of
the bundled Cyrillic list. It appends the 4,096 most frequent missing
token IDs from the 310 Python files directly under `terminal/tools`,
breaking ties by ID. No benchmark completions enter the vocabulary.
The 63,059-row list changes the draft head only. The target still
verifies against all 248,320 rows.

## Coverage before timing

On previous 4 / 3 outputs from [stage 16](STAGE-16.md), the percentage
of token positions covered changed as follows.

| Task | Cyrillic | Mixed |
| --- | ---: | ---: |
| Python | 94.66% | 96.83% |
| JSON | 97.40% | 98.44% |
| Long log | 97.31% | 98.44% |
| B-tree | 99.05% | 99.13% |
| Story | 99.78% | 99.78% |
| Itinerary | 99.78% | 99.78% |

## Model

| Task | Cyrillic | Mixed | Change | Pair A | Pair B | Pair C | Pair D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 65.18 | 65.43 | +0.39% | +1.71% | -3.90% | +2.06% | +1.72% |
| All Russian | 70.50 | 70.21 | -0.41% | +2.08% | -5.59% | +1.35% | +0.54% |
| B-tree | 74.28 | 74.18 | -0.13% | -2.99% | -5.76% | +4.39% | +4.52% |
| Story | 61.52 | 60.83 | -1.11% | +3.64% | -6.86% | -1.14% | -0.16% |
| Itinerary | 77.91 | 78.06 | +0.18% | +5.76% | -3.81% | +1.38% | -2.57% |
| Python | 68.04 | 69.75 | +2.51% | +2.72% | -2.62% | +1.80% | +8.44% |
| JSON | 48.45 | 49.10 | +1.34% | +5.06% | -1.63% | +5.74% | -4.11% |
| Long log | 70.60 | 70.11 | -0.69% | -5.11% | -3.29% | -0.77% | +6.88% |

| Metric | Cyrillic | Mixed |
| --- | ---: | ---: |
| Tokens/s | 65.18 | 65.43 |
| Mean seconds for 18 requests | 64.50 | 64.15 |
| Short TTFT (ms) | 338.98 | 339.76 |
| First long TTFT (ms) | 3,658.24 | 3,682.12 |
| Cached long TTFT (ms) | 1,112.94 | 1,112.51 |
| Draft acceptance (%) | 70.23 | 69.46 |
| Expert cache hits (%) | 75.37 | 75.43 |


[144 requests](stage-18.csv) generated 27,648 measured tokens.
Each process used the same regular [stage 15 build](STAGE-15.md),
11,000 MiB, six CPU threads, four swaps, boost 3 and MTP 8 / 0.48.
All eight launches held 3,966 experts without cache growth.
Rates use total tokens divided by total decode time. TTFTs are medians.
All 32 probes passed. Eight of 72 paired completions matched token for token.
Coverage alone cannot predict how often the model proposes the
correct token or how long the larger projection takes.

## Reproduction

Use the [stage 15 setup](STAGE-15.md#reproduction) with `$regularExe`.
Generate the list once in a fresh directory. The script refuses to
overwrite an existing file. Use the same Qwen4 tokenizer for both runs.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$env:STRATA_POLY_DOWN_REUSE = "0"
$env:STRATA_POLY_SYNC_RANK = "0"
$env:STRATA_POLY_SWAP_PROFILE = "0"
$env:STRATA_POLY_ZERO_STAGED_Q8 = "0"
$tokenizer = (Get-Content -LiteralPath $config -Raw | ConvertFrom-Json).tokenizer
python -B "$scripts/mixed_vocab.py" $tokenizer mixed.bin
if ($LASTEXITCODE) { throw "Vocabulary generation failed" }
$names = "baseA","mixA","mixB","baseB","mixC","baseC","baseD","mixD"
foreach ($label in $names) {
    $flags = @(& "$scripts/profile.ps1" -BudgetMiB 11000)
    if ($label.StartsWith("mix")) { $flags[7] = (Resolve-Path ./mixed.bin).Path }
    python -B "$scripts/measure.py" $label $regularExe $config --tools $tools --more-ru --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

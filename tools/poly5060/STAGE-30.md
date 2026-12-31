# Stage 30 | Short Qwen4 MTP chains on the installed engine

The short window increased pooled decoding throughput by **9.6%**
on the installed binary. It won 21 of 24 matched requests. This is
a comparison with the existing [stage 25 fast profile](STAGE-25.md).
The normal profile, precision, context limit and executable are unchanged.

## Independent check

Repeat the [stage 28 free generation test](STAGE-28.md#free-generation)
with the installed stage 24 executable (SHA-256 prefix `cf45205d6bd9`)
and reverse the order within each suite. Start with the same expert
profile each time. Use dynamic placement, seven CPU threads, eight
swaps, 13,750 MiB, Q8 KV and a 1,048,576-token limit. The longest
test prompts are only a few thousand tokens. Each process ran a
64-token warmup, two rotated rounds of six requests at temperature
zero, then four short probes. The baseline selected window 8 by
default. Set `STRATA_POLY_MTP_WINDOW=3` and `STRATA_POLY_MTP_CUM=1`
together for the candidate. Both logged a threshold of 0.45.

| Block | Launch order | GPU experts each | 8 tok/s | 3 tok/s | Wins for 3 | Median paired change |
|---|---|---:|---:|---:|---:|---:|
| G, holdout | 8 then 3 | 5171 | 66.67 | 76.87 | 12/12 | +12.72% |
| H, more Russian | 3 then 8 | 5202 | 77.52 | 80.37 | 9/12 | +4.75% |
| Pooled | | | 71.69 | 78.58 | 21/24 | +8.16% |

Rates divide the total output count by the total reported decode
time for [measured requests](stage-30-requests.csv) with rep >= 0.
All measured outputs reached 192 tokens. The [launch data](stage-30-launches.csv)
includes minimum free VRAM sampled every 250 ms.

| Group | Pairs | 8 tok/s | 3 tok/s | Median to token 32 at 8 / 3, ms |
|---|---:|---:|---:|---:|
| Russian | 12 | 76.59 | 82.40 | 787.5 / 721.2 |
| Short Python | 4 | 72.49 | 80.61 | 822.8 / 755.3 |
| JSON | 4 | 64.95 | 73.20 | 869.9 / 806.5 |
| Long Python | 4 | 65.21 | 72.04 | 1719.5 / 1709.6 |
| Long Python repeats only | 2 | 61.18 | 68.04 | 690.4 / 655.3 |

Overall median first-token latency fell from 352.5 to 338.5 ms,
and time to token 32 from 795.2 to 765.4 ms. In H alone these
medians rose by 27.2 and 6.5 ms respectively. Total measured wall
time fell from 76.15 to 69.88 s. Expert hits were 84.98% and 84.93%.
Draft acceptance increased from 68.08% to 71.21%. All 16 probes
passed. Only 2 of 24 response pairs were token-identical, so the
change in generated work can affect timing. Broader quality remains
untested.

Across E through H, both executables combined, window 3 won all
four blocks and 38/48 requests. Pooled rates were 71.02 and 75.89
tok/s (+6.9%), with a median paired gain of 6.94%. No pair fell
below 30 tok/s. The four long repeats had similar median latency
to token 32 (716.2 and 717.0 ms). Different builds and varying
background load limit extrapolation from these pooled results.

## Reproduction

Use the [stage 27 setup](STAGE-27.md#reproduction) in a new directory
with the installed executable, stage 25 environment and no swap audit,
tracing, fixed expert count or half-life override.

~~~powershell
$env:STRATA_SPEC_FIXED = '1'
$env:STRATA_POLY_MIRROR = '1'
$env:STRATA_POLY_WIN_DIRECT = '0'
foreach ($label in 'baseG','m3G','m3H','baseH') {
    $env:STRATA_POLY_MTP_WINDOW = if ($label.StartsWith('m3')) { '3' } else { $null }
    $env:STRATA_POLY_MTP_CUM = if ($label.StartsWith('m3')) { '1' } else { $null }
    $suite = if ($label.EndsWith('H')) { '--more-ru' } else { '--holdout' }
    Copy-Item stock.prof "$label.prof"
    python -B "$scripts/measure.py" $label $exe $fast --tools $tools $suite --rotate --record-inputs --rounds 2 --length 192 --sample-gpu 0 --extra --expert-profile "$PWD/$label.prof"
    if ($LASTEXITCODE) { throw "Measurement failed for $label" }
    python -B "$scripts/checks.py" $fast --tools $tools $label
    if ($LASTEXITCODE) { throw "Probe failed for $label" }
}
~~~

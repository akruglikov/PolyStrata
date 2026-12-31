# Stage 28 | Qwen4 draft length and verification time

The shorter window improved pooled free generation by 4.3% on the
experimental build. Keep the original profile pending an independent
check with the installed executable and reversed launch order.

## Measurement

[Replay](replay.py) now accepts `--steps`. It asks the engine to
trace each solo step taking at least 0.01 ms. It splits the trace at
each answer and checks the decoded token count, draft offers and
acceptances against the engine totals. The existing checks still
verify every forced output ID, zero swaps, and stable draft schedules
and expert hit counts across warm repeats of each configuration.
Timing includes tracing overhead in both arms.

Use the [stage 27](STAGE-27.md) binary and baseA recordings. For
each of Python, JSON and Russian prose, force the same 192 output
tokens at both MTP limits. The first token belongs to prefill.
Replay uses fixed costs and the same 4,800 GPU experts throughout.
It runs each recording four times per process, dropping the first
timing from the comparison. The two MTP limits may produce different
draft schedules. Matching schedules are required within each arm.

With a window of eight the engine uses its cumulative confidence
rule. Set `STRATA_POLY_MTP_CUM=1` explicitly at three to retain that
rule. A limit of three allows two MTP drafts alongside the current
token. Lookups of repeated text can still use wider windows.
The fixed-cost MTP path in [Guesses](../../engine/src/poly/guesses.hpp)
uses cumulative confidence and skips the live marginal cost test.
Changing the draft cost table alone would miss this decision.

The [per-run data](stage-28.csv) and [window totals](stage-28-windows.csv)
include cold repeat 0. Each window row groups steps of the same
verified width within one repeat. CPU expert time can overlap GPU
work. It is already included in elapsed time. The stage measures
the cost of following a known answer. No claim about the quality
or speed of freely sampled answers follows from this test alone.

## Replay results

Rates pool 573 decoded tokens over the warm runs. Median rate
uses the middle duration. CV is the sample coefficient of variation
of decode time. Verification and draft shares use summed step
execution time. The remaining time covers commit and overhead.
Draft counts include proposals from text lookup.

| Task | Limit | Tok/s | Median tok/s | CV | Steps per answer | Accepted / offered | VRAM hits | Verify | Draft |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Python | 8 | 71.10 | 74.12 | 7.84% | 108 | 83 / 134 | 84.42% | 90.03% | 8.80% |
| Python | 3 | 75.03 | 74.79 | 1.51% | 106 | 85 / 125 | 84.87% | 90.51% | 8.19% |
| JSON | 8 | 36.00 | 35.60 | 3.14% | 81 | 110 / 186 | 40.01% | 94.06% | 5.33% |
| JSON | 3 | 35.93 | 36.19 | 3.51% | 78 | 113 / 199 | 38.70% | 95.67% | 3.73% |
| Russian | 8 | 41.36 | 41.61 | 2.53% | 109 | 82 / 103 | 40.36% | 91.92% | 7.28% |
| Russian | 3 | 38.01 | 37.45 | 2.82% | 109 | 82 / 103 | 40.33% | 92.06% | 7.18% |

For Python the median gain was below 1%. For JSON the shorter
MTP limit coincided with more total proposals and a lower hit rate.
For Russian both limits resulted in identical schedules by step
and width but slightly different expert lookup counts (69,464 and
69,360). Even on the same output IDs this is an imperfect control.
Recorded answers with the cache frozen are especially sensitive
to the seed profile. Here JSON and Russian had far fewer hits than
under dynamic placement.

## Free generation

Restore dynamic expert placement, disable step tracing and run the
[stage 27](STAGE-27.md) protocol with the original cache half-life.
Use the same seed profile for each process. Compare the 12 measured
answers per launch in [request order](stage-28-live.csv). Negative
repeat indices denote warmup or probes. The [launch table](stage-28-launches.csv)
includes the residency and transfer counts for the whole process.

| Suite | Order | 8 tok/s | 3 tok/s | Wins for 3 | Median paired change |
|---|---|---:|---:|---:|---:|
| E, holdout | 3 then 8 | 69.02 | 70.29 | 8/12 | +2.98% |
| F, more Russian | 8 then 3 | 71.75 | 76.76 | 9/12 | +9.51% |
| Pooled | | 70.36 | 73.38 | 17/24 | +4.61% |

The rate pools output counts over reported decode time. Russian
went from 73.94 to 75.06 tok/s, Python from 70.17 to 73.38 and JSON
from 61.70 to 68.77. Draft acceptance rose from 69.15% to 71.17%.
Expert hit rates were 84.97% and 85.16%. Median time to the first
token on prompts shorter than 500 tokens fell from 416.5 to 372.9 ms
and time to token 32 from 905.1 to 856.5 ms. Total measured request
time fell from 78.06 to 74.74 seconds.

GPU expert counts matched in E. The short window had 32 more GPU
experts in F. Only one of 24 paired responses matched token for
token. All 16 short probes passed. The comparison includes changes
in generated text and does not establish equal quality.

## Reproduction

Use the [stage 27 setup](STAGE-27.md) in a new directory, with
`$recording` pointing to its private baseA JSONL and the same
`stock.prof`. Use the fast environment and keep the full mirror
and cache half-life override unset.

~~~powershell
$env:STRATA_SPEC_FIXED = '1'
$env:STRATA_POLY_MIRROR = '1'
$env:STRATA_POLY_WIN_DIRECT = '0'
$env:STRATA_POLY_SWAP_AUDIT = $null
$env:STRATA_GPU_EXPERTS = '4800'
foreach ($label in 'code8','data8','data3','code3','ru3','ru8') {
    $case = $label.Substring(0,$label.Length-1)
    $env:STRATA_POLY_MTP_WINDOW = $label.Substring($label.Length-1)
    $env:STRATA_POLY_MTP_CUM = if ($label -in 'code8','data8') { $null } else { '1' }
    python -B "$scripts/replay.py" $label $exe $fast $recording --profile stock.prof --repeat 4 --case $case --steps
    if ($LASTEXITCODE) { throw "Replay failed for $label" }
}
$env:STRATA_GPU_EXPERTS = $null
$env:STRATA_POLY_SWAP_AUDIT = '1'
$env:STRATA_POLY_MTP_CUM = '1'
foreach ($label in 'm3E','baseE','baseF','m3F') {
    $env:STRATA_POLY_MTP_WINDOW = if ($label.StartsWith('m3')) { '3' } else { '8' }
    $suite = if ($label.EndsWith('F')) { '--more-ru' } else { '--holdout' }
    Copy-Item stock.prof "$label.prof"
    python -B "$scripts/measure.py" $label $exe $fast --tools $tools $suite --rotate --record-inputs --rounds 2 --length 192 --sample-gpu 0 --extra --expert-profile "$PWD/$label.prof"
    if ($LASTEXITCODE) { throw "Measurement failed for $label" }
    python -B "$scripts/checks.py" $fast --tools $tools $label
    if ($LASTEXITCODE) { throw "Probe failed for $label" }
}
~~~

Keep engine logs, traces, seed profiles and token recordings local.

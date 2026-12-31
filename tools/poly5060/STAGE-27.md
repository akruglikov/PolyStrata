# Stage 27 | Adapting the Qwen4 expert cache to changing prompts

**Keep the default of 128 tokens.** At 256 the cache needed 26.6%
fewer swaps, but throughput gains did not repeat consistently and
the median time to first token rose by 25 ms. The 32-token setting
cost more swaps and slowed JSON. The installed fast profile is unchanged.

## Hypothesis

[Stage 26](STAGE-26.md) removed the return copies for expert swaps
without improving generation speed. Here the question is whether
the GPU can spend more time computing the right experts by adapting
to a new topic sooner.

The engine decays each recent usage count by
`exp2(-written / half_life)`. After 128 output tokens, 50% of a
count remains under the default policy and 6.25% remains with a
32-token half-life. Both the background ranker and the foreground
fallback call `swap_half()`.

On Windows CUDA, Qwen4 previously read `STRATA_POLY_WARM_SWAP_HALF`
only with a positive batch setting. This revision reads the same
1–4096 token override in single-sequence mode without turning on
batched pinning or changing the number of swaps. With the variable
unset, the default stays at 128. The engine logs the effective value
when set or when swap auditing is requested.

## Protocol

The [launches](stage-27-launches.csv) and
[requests](stage-27.csv) use the same Release CUDA binary, fresh
copies of one seed expert profile and the [stage 25 fast
settings](STAGE-25.md). The RTX 5060 Ti 16 GB and Xeon E5-1650 v4
run Qwen4 with a 13,750 MiB budget, seven threads, eight swaps, the
ordinary pinned mirror, fixed draft costs and a 1,048,576-token Q8
KV limit. The exercise covers prompts up to 3,651 tokens.

After a 64-token warmup, each process answers six prompts twice,
rotated by one position on the second pass. Each measured answer
has 192 tokens. Four known-answer probes run last. Throughput pools
tokens over decode time. Elapsed time includes prefill. Both exclude
warmup, startup and probes. Short latency is the median wall time to
the first or 32nd token on prompts under 500 tokens. Swap counters
include warmup and probes. Minimum free VRAM is sampled every 250 ms.

## First two suites

The 128 and 32 runs reverse order between suites. The 256 runs
follow both pairs. A uses holdout prompts, B uses more-ru.

| Half-life | A tok/s | B tok/s | Pooled tok/s | Russian | Python | JSON | VRAM hits | Draft acceptance | First token ms | 32 tokens ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 128 | 68.14 | 61.66 | 64.74 | 62.09 | 70.06 | 63.21 | 84.84% | 69.04% | 323 | 838 |
| 32 | 68.92 | 72.92 | 70.87 | 75.12 | 72.36 | 58.51 | 84.74% | 68.89% | 340 | 867 |
| 256 | 72.80 | 72.40 | 72.60 | 74.72 | 72.65 | 66.81 | 85.55% | 69.72% | 313 | 758 |

### Sensitivity to delays

The 32-token setting won 14 of 24 comparisons. Its median paired
gain was 0.43%. One baseline Russian answer ran at 22.85 tokens/s
versus 87.74 for the matching prompt with faster decay. Removing
the whole pair as a sensitivity check leaves 70.35 versus 70.28
tokens/s. JSON fell from 63.21 to 58.51 tokens/s. The shorter
history increased swaps from 18,218 to 20,062 across both launches.
Keep all requests in the primary comparison.

With slower decay (256), 17 of 24 answers ran faster. The median
paired gain was 3.73%. Without the same slow pair, throughput rose
from 70.35 to 72.22 tokens/s (+2.67%). Swaps fell to 13,029.
This warranted repeating the comparison in both orders.

## Repeat and decision

C repeats the prompts in A with 256 first. D repeats B with 128
first. These two new comparisons gave the following results.

| Pair | 128 tok/s | 256 tok/s | Wins for 256 | Median paired change |
|---|---:|---:|---:|---:|
| C | 71.37 | 59.16 | 1/12 | −14.89% |
| D | 70.21 | 70.74 | 6/12 | −3.25% |

Across all four pairs the two settings split the 48 requests evenly.
The median paired change was +0.04%. The totals include the slowdown
in C and the single slow answer in B.

| Half-life | Pooled tok/s | Russian | Python | JSON | VRAM hits | Draft acceptance | First token ms | 32 tokens ms | Elapsed s | Swaps |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 128 | 67.63 | 68.40 | 68.42 | 63.98 | 84.77% | 69.08% | 323 | 813 | 159.85 | 35,999 |
| 256 | 68.27 | 70.50 | 67.29 | 64.08 | 85.35% | 68.62% | 348 | 821 | 159.22 | 26,415 |

The pooled gain of 0.96% reverses to a loss of 3.61% (70.57 to
68.02 tokens/s) when excluding the pair below 30 tokens/s. The cache
started with 5,108–5,202 resident experts, and background load can
vary between launches. Only 3/48 whole responses for 256 and 1/24
for 32 matched the respective baseline token for token. All 40
short probes passed. These probes cannot establish general quality
equivalence. The minimum observed free VRAM was 877 MiB.

## Reproduction

Use a fresh PowerShell session with the [stage 26 setup](STAGE-26.md)
and set `$exe` to this revision's build. Leave the full mirror and
fixed expert count disabled. Use the ordinary fast config throughout.

~~~powershell
$env:STRATA_SPEC_FIXED = '1'
$env:STRATA_POLY_MIRROR = '1'
$env:STRATA_POLY_WIN_DIRECT = '0'
$env:STRATA_POLY_SWAP_AUDIT = '1'
foreach ($label in 'baseA','h32A','h32B','baseB','h256B','h256A','h256C','baseC','baseD','h256D') {
    $env:STRATA_POLY_WARM_SWAP_HALF = if ($label.StartsWith('h32')) { '32' } elseif ($label.StartsWith('h256')) { '256' } else { $null }
    $suite = if ($label -match '[BD]$') { '--more-ru' } else { '--holdout' }
    Copy-Item stock.prof "$label.prof"
    python -B "$scripts/measure.py" $label $exe $fast --tools $tools $suite --rotate --record-inputs --rounds 2 --length 192 --sample-gpu 0 --extra --expert-profile "$PWD/$label.prof"
    if ($LASTEXITCODE) { throw "Measurement failed for $label" }
    python -B "$scripts/checks.py" $fast --tools $tools $label
    if ($LASTEXITCODE) { throw "Probe failed for $label" }
}
~~~

Check the `Qwen4 expert usage half-life` line in the local logs before
comparing results. Keep the raw recordings and logs private.

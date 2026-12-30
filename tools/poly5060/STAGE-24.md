# Stage 24 | Qwen4 latency, expert swaps and VRAM

The [stage 23](STAGE-23.md) settings cut the median wait for the first
token of a repeated long prompt from 1,020 to 138 ms even at 12,500 MiB.
Decode throughput varied by workload at this budget. The 13,750 MiB profile
won both suites on decode throughput and elapsed request time. It left
as little as 720 MiB free in the samples.

## Budget comparison

All three profiles use eight expert swaps. The control is the original
12,500 MiB profile. Both other rows apply the [15 settings](latency-env.json).
Each row combines 24 requests. Rates pool tokens and decode time, waits are
medians in milliseconds and elapsed time sums all requests in seconds.

| Profile | MiB | Tokens/s | Russian | Python | JSON | Short | First long | Cached long | Elapsed | Expert hits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 12500 | 63.86 | 66.70 | 66.73 | 54.67 | 375 | 3498 | 1020 | 89.00 | 81.70% |
| low | 12500 | 61.98 | 63.95 | 60.85 | 56.03 | 354 | 2559 | 138 | 86.74 | 82.27% |
| fast | 13750 | 67.17 | 67.05 | 75.47 | 59.17 | 334 | 2348 | 140 | 80.42 | 85.30% |

The lower budget with the settings enabled gave 57.05 vs 61.76 tokens/s
on the holdout suite and 67.83 vs 66.12 on the extended Russian suite.
It ran first on a machine that had been running a different model. The
control ran last in the budget comparison. Treat this as a screening test.

The fast profile gained 5.2% on pooled throughput and saved 9.6% on
elapsed time. The mean of the two paired throughput changes was +5.2%
(approximate 95% t interval −4.4% to +14.7%, one degree of freedom).
For the lower budget it was −2.5% (−67.4% to +62.4%). Two suites give
little precision. The [earlier four pairs](STAGE-23.md) remain a separate
measurement. Both experiments used the same binary, weights and prompts.

## Expert transfers

Both variants keep the fast profile and its 13,750 MiB budget. The swap
variant raises the swap limit from 8 to 16. The pin variant also enables
bulk pinning. The ordinary mirror already pinned the experts outside VRAM.
Both bulk runs reported 4,357 experts in six slabs totalling 8.50 GiB.

| Profile | Tokens/s | Russian | Python | JSON | Short ms | First long ms | Cached long ms | Elapsed s | Expert hits | Min free MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fast | 67.17 | 67.05 | 75.47 | 59.17 | 334 | 2348 | 140 | 80.42 | 85.30% | 720 |
| swap | 69.44 | 68.69 | 70.71 | 70.10 | 347 | 2390 | 136 | 79.16 | 86.51% | 585 |
| pin | 57.82 | 50.61 | 69.56 | 66.91 | 720 | 2627 | 449 | 100.70 | 86.79% | 715 |

The 16-swap variant improved decode throughput in both suites. Its mean
paired gain was 3.4% (95% t interval −8.3% to +15.2%). The difference in
total request time was 1.26 s over 24 requests. Python throughput fell
6.3% and the minimum sampled free memory dropped to 585 MiB. The cache also
started with different numbers of experts across processes. Keep eight
swaps for general use. The JSON result warrants a separate test on longer
structured outputs before changing this setting.

The second story in pinG took 15.98 s to decode, up from 3.02 s in the
first round. GPU utilization had a median of 1% during this outlier.
The cause is unknown. Excluding the matching request from all three runs
still gives 84.02 s for pin vs 75.61 s for swap and 76.83 s for fast over
the remaining 23 requests per profile. The table includes the outlier.

All 40 known-answer probes passed. Only 1 of 24 paired outputs matched
exactly between base and fast and 2 of 24 between base and low. Neither
16-swap variant matched any complete fast output. Changing token sequences
also changes the work performed. The probes do not measure overall quality
or establish performance with vision, very long contexts or reasoning.

## Reproduction

Use the [stage 23 procedure](STAGE-23.md#reproduction), including the CUDA
build, model, two rounds of six prompts, greedy decoding, 192 output tokens
per prompt and four known-answer checks in each process. Use F for the
holdout suite and G for the extended Russian suite. Start each process with
the ordinary environment and apply the changes below only to that process.

| Prefix | Budget MiB | Environment overrides | Expert swaps |
|---|---:|---|---:|
| base | 12500 | none | 8 |
| low | 12500 | latency-env.json | 8 |
| fast | 13750 | latency-env.json | 8 |
| swap | 13750 | latency-env.json | 16 |
| pin | 13750 | latency-env.json plus STRATA_POLY_BULK_PIN_MIRROR=1 | 16 |

For the 16-swap rows replace the value following `--expert-swaps` in
the output of `tuned.ps1` before writing the measurement config. The run
order was lowF, fastF, fastG, lowG, baseG, baseF, swapF, pinF, pinG, swapG.
The [CSV](stage-24.csv) lists measured requests in order. It excludes load
time, the 64-token warmup and the correctness probes from request totals.
Load time, initial resident expert count and minimum free VRAM sampled at
250 ms intervals are process metrics repeated on each row.

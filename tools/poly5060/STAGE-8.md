# Stage 8 | Same-binary selector comparison

**Leave `STRATA_POLY_SMALL_SWAP` off for the next CPU experiments.**
The default selector averaged 59.23 tokens/s, the bounded one 58.53
(−1.17%). The difference was small but negative in both pairs. Throughput
on the three Russian tasks changed by +0.20%. Python lost 7.63%.

[All 72 requests](stage-8.csv) · [Engine commit](https://github.com/akruglikov/PolyStrata/commit/5184e2787bd01ad069e5ac3f537984e00f5cbf36) · [CPU profile](STAGE-7.md)

## Test

Four fresh launches of the same executable on 29 December 2026 used
the [stage 5 settings](STAGE-5.md) and identical inputs, weights and
expert profile. Each loaded 3,966 resident experts with initial MTP
threshold 0.48. Process logs confirmed the bounded path ran only in the
two enabled launches. Sampling and profiling were off. The launch order
was off1 (57.35 tokens/s), on1 (56.74), on2 (60.45), off2 (61.23).
Each generated 3,456 measured tokens across 18 requests.

Decode tokens/s divides output tokens by summed decode seconds. TTFT is
the median. Pair percentages compare enabled with disabled in the same
block. Calculations use unrounded values.

| Task | Default | Bounded | Change | First pair | Reverse pair |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 59.23 | 58.53 | -1.17% | -1.07% | -1.28% |
| All Russian | 61.53 | 61.65 | +0.20% | -0.65% | +1.10% |
| B-tree | 63.75 | 64.34 | +0.93% | +0.06% | +1.88% |
| Story | 54.75 | 55.40 | +1.19% | +0.18% | +2.26% |
| Itinerary | 67.54 | 66.37 | -1.74% | -2.41% | -1.04% |
| Python | 64.83 | 59.88 | -7.63% | -10.27% | -4.63% |
| JSON | 45.21 | 45.03 | -0.41% | +0.68% | -1.60% |
| Long log | 66.63 | 66.95 | +0.47% | +5.91% | -4.79% |

| Metric | Default | Bounded |
| --- | ---: | ---: |
| Tokens/s | 59.23 | 58.53 |
| Mean seconds for 18 requests | 69.63 | 70.35 |
| Short TTFT (ms) | 346.61 | 336.46 |
| First long TTFT (ms) | 3,672.45 | 3,669.09 |
| Cached long TTFT (ms) | 1,077.40 | 1,120.42 |
| Draft acceptance (%) | 66.10 | 64.62 |
| Expert cache hits (%) | 75.36 | 75.29 |

All 16 short answer checks passed. Four of 36 paired full answers matched
token for token. Different generated tokens and draft acceptance can change
work per token. With only two processes per mode, these measurements do not
establish a fixed penalty. They provide no evidence of a general speedup
from enabling this switch on the merged build.

## Reproduction

Use the [stage 5 loop](STAGE-5.md#reproduction) with the following build map
and launch order. Replace the selector assignment inside the loop with
`$env:STRATA_POLY_SMALL_SWAP = if ($key -eq "on") { "1" } else { "0" }`.

```powershell
$bins = @{off=$newForkExe; on=$newForkExe}
$names = "off1", "on1", "on2", "off2"
```

# Stage 7 | CPU expert profile across the refactor

**Start CPU work in [cpu_experts.cpp](../../engine/src/poly/cpu_experts.cpp).**
The merged engine reported 8.096 ms of CPU expert work per output token
and 0.169 ms for swap ranking on the caller. The CPU timer spans the expert
region including coordination and can overlap GPU work. It does not imply
that removing the CPU cost would save that much wall time.

[Request timings](stage-7.csv) · [Decode profiles](stage-7-profile.csv) · [Unprofiled comparison](STAGE-6.md)

## Matched rerun

Both forks used the bounded selector, the same expert profile, 3,966 resident
experts, MTP window 8 and initial threshold 0.48. Each launch had three rounds
of six tasks, 192 tokens per task, with the [stage 5 model and settings](STAGE-5.md).
There were 72 measured requests and 13,824 tokens. All 16 short probes passed.

The previous fork uses [cc34a0f](https://github.com/akruglikov/PolyStrata/commit/cc34a0f9c81c6c418fb9f7926107e3bd89fa3295)
and the updated fork uses [5184e27](https://github.com/akruglikov/PolyStrata/commit/5184e2787bd01ad069e5ac3f537984e00f5cbf36).
Enabling profiling changes timing, so these are separate from stage 6.
The difference between the forks in this series was only −0.50%.
The larger decline observed across sessions in stage 6 did not repeat.

| Launch order | Decode (tokens/s) | CPU experts (ms/token) | Ranker (ms/token) |
| --- | ---: | ---: | ---: |
| prevprof1 | 61.26 | 7.795 | 0.170 |
| forkprof1 | 60.99 | 7.887 | 0.166 |
| forkprof2 | 59.05 | 8.305 | 0.173 |
| prevprof2 | 59.38 | 8.116 | 0.174 |

| Metric | Before | After | Change |
| --- | ---: | ---: | ---: |
| Tokens/s | 60.307 | 60.003 | -0.50% |
| Decode ms/token | 16.582 | 16.666 | +0.51% |
| CPU expert ms/token | 7.956 | 8.096 | +1.77% |
| Caller rank ms/token | 0.172 | 0.169 | -1.53% |
| Host sync ms/token | 0.769 | 0.760 | -1.19% |
| Route wait ms/token | 0.003 | 0.003 | +0.10% |
| Stage wait ms/token | 0.000 | 0.000 | — |
| CPU expert uses/token | 92.746 | 92.286 | -0.50% |
| GPU expert uses/token | 305.317 | 309.393 | +1.33% |
| CPU µs per reported use | 85.777 | 87.730 | +2.28% |
| Host to device MiB/token | 4.466 | 4.504 | +0.85% |
| Rank predictions used (%) | 2.222 | 1.974 | -11.14% |
| GPU utilization (%) | 87.112 | 87.756 | +0.74% |
| Memory utilization (%) | 38.733 | 38.497 | -0.61% |
| SM clock (MHz) | 2772.602 | 2773.838 | +0.04% |
| Board power (W) | 69.847 | 69.452 | -0.57% |

| Task | CPU ms/token before | CPU ms/token after | CPU uses/token after | Decode ms/token after |
| --- | ---: | ---: | ---: | ---: |
| B-tree | 5.794 | 5.841 | 61.491 | 15.374 |
| Story | 7.918 | 7.871 | 83.495 | 17.704 |
| Itinerary | 5.082 | 5.053 | 51.505 | 14.585 |
| Python | 7.881 | 8.009 | 91.822 | 15.586 |
| JSON | 14.208 | 14.375 | 181.306 | 21.350 |
| Long log | 6.850 | 7.429 | 84.095 | 15.397 |

CPU and GPU counts include speculative work. Rates use summed times and
counts. Rank reuse divides successful predictions by hits plus both types
of misses. Board metrics average each request's first-token-to-end samples,
then average requests. Changes are relative to the previous build.

JSON showed the highest CPU time per output token. Test CPU task sizes at
the model's 2,048 hidden and 512 intermediate dimensions on six workers.
Check both Q4_K / Q6_K and Q5_K / Q5_K gate-up / down combinations. Keep
ranker selection fixed when timing CPU changes.

## Reproduction

In the [stage 5 loop](STAGE-5.md#reproduction) use these settings and add
`--sample-gpu 0` immediately before `--extra`. Keep `STRATA_POLY_SMALL_SWAP`
set to `1` for **all** launches, replacing the label-based assignment.
Run the last command below after generating the timings.

```powershell
$bins = @{prevprof=$previousForkExe; forkprof=$newForkExe}
$names = "prevprof1", "forkprof1", "forkprof2", "prevprof2"
$env:STRATA_POLY_SWAP_PROFILE = "1"
python -B "$scripts/swap_report.py" @names --csv profile.csv
```

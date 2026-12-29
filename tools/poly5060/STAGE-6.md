# Stage 6 | Engine refactor on RTX 5060 Ti

**The merged fork averaged 56.13 tokens/s versus 59.55 on stock (−5.74%).**
The first pair favored the fork (+3.07%) and the second favored stock
(−13.75% for the fork). These runs did not reproduce the stage 5 advantage.
Keep the selector opt-in pending a comparison within the same binary.

[Upstream f40d2dc](https://github.com/simplexai-labs/PolyStrata/commit/f40d2dc4824e2ecbf862a7be74ade38bdad4aee4) · [Merged fork 5184e27](https://github.com/akruglikov/PolyStrata/commit/5184e2787bd01ad069e5ac3f537984e00f5cbf36) · [Request timings](stage-6.csv) · [Previous timings](stage-5.csv)

The only conflict was the include block in `engine.cpp`. The merge keeps
`engine_internal.hpp`, `small_swap.hpp` and `swap_profile.hpp`. Comparing the
engine diff against the respective upstream revisions gave the same 372
added and 11 removed lines. All 1,000 selector comparisons and the KV clear
test passed. Both ranker modes returned matching checksums across six
synthetic inputs after relinking with the new engine modules.

## Model comparison

Previous columns use `newstock1/2` and `newfork1/2` from [stage 5](STAGE-5.md)
on upstream 365b99f. The two new columns use four fresh processes on f40d2dc
in the order below. So the fork update compares separate sessions and can
include system drift. Both sessions used the same six prompts, weights and
expert profile on 29 December 2026. Each new build generated 6,912 tokens
across 36 requests. The bounded selector was enabled only on the forks.
Profiling and GPU sampling were off.

Throughput divides output tokens by summed decode seconds. TTFT is median
time to first token. Times exclude model loading, warmup and probes.
Percentages use unrounded values.

| Metric | Previous stock | Previous fork | Stock | Fork |
| --- | ---: | ---: | ---: | ---: |
| Decode (tokens/s) | 56.68 | 60.76 | 59.55 | 56.13 |
| Mean seconds for 18 requests | 72.60 | 68.24 | 69.57 | 73.27 |
| Short TTFT (ms) | 352.12 | 330.06 | 343.91 | 345.85 |
| First long TTFT (ms) | 3,713.23 | 3,765.11 | 3,675.35 | 3,676.54 |
| Cached long TTFT (ms) | 1,137.83 | 997.06 | 1,280.24 | 1,298.16 |
| Draft acceptance (%) | 64.92 | 66.38 | 65.23 | 65.11 |
| Expert cache hit rate (%) | 75.49 | 74.89 | 75.06 | 75.28 |

| Task (tokens/s) | Previous stock | Previous fork | Stock | Fork | Fork update | Fork vs stock on f40d2dc |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 56.68 | 60.76 | 59.55 | 56.13 | -7.62% | -5.74% |
| All Russian | 59.00 | 63.17 | 61.45 | 59.71 | -5.48% | -2.83% |
| B-tree | 61.73 | 67.95 | 63.82 | 63.49 | -6.56% | -0.51% |
| Story | 53.78 | 55.81 | 54.26 | 53.14 | -4.78% | -2.07% |
| Itinerary | 62.29 | 67.33 | 67.94 | 63.80 | -5.24% | -6.09% |
| Python | 61.75 | 62.44 | 63.39 | 51.03 | -18.27% | -19.50% |
| JSON | 44.48 | 48.73 | 47.08 | 46.64 | -4.29% | -0.95% |
| Long log | 61.25 | 67.91 | 66.98 | 64.02 | -5.72% | -4.41% |

| Order | Build | Decode (tokens/s) | Seconds for 18 requests | Experts in VRAM |
| --- | ---: | ---: | ---: | ---: |
| 1 | stock1 | 57.19 | 72.21 | 3966 |
| 2 | fork1 | 58.95 | 70.23 | 3966 |
| 3 | fork2 | 53.56 | 76.31 | 3966 |
| 4 | stock2 | 62.10 | 66.93 | 3966 |

The last Python request in fork2 ran at 25.61 tokens/s. The other five
Python requests on the fork ranged from 58.84 to 73.10. All measurements
remain in the tables. As a sensitivity check, excluding the entire Python
task on both sides gives 57.27 vs 58.83 tokens/s (−2.65%) for the remaining
five tasks. The measurements do not explain that slow request. The update
reduced observed fork throughput by 7.62% across sessions, while stock rose
by 5.05%. Separate binaries, scheduling and differing generated tokens
prevent attributing the change to any single code path.

## Checks

All 16 short probes passed. Full 192-token completions matched in 4/36
stock vs fork comparisons. Repeat launches of stock matched on 2/18
requests and repeats of the fork on 2/18. Longer answers vary even
with greedy decoding. These checks do not measure answer quality.

## Reproduction

Follow the [stage 5 instructions](STAGE-5.md#reproduction) with the two
new binaries, changing just the build map and launch order.

```powershell
$bins = @{stock=$newStockExe; fork=$newForkExe}
$names = "stock1", "fork1", "fork2", "stock2"
```

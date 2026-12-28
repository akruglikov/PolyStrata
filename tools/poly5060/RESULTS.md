# Stage 1 on the RTX 5060 Ti

On 28 December 2026, [bounded candidate selection](../../engine/src/poly/small_swap.hpp)
and two cache settings together raised decode throughput from **56.20 to 59.46 tokens/s**
(+5.79%). With the same two settings, stock PolyStrata already reached **59.14 tokens/s**.
The observed 0.53% gap is smaller than the variation between the two tuned fork runs
(57.45 and 61.62 tokens/s). These measurements do not establish a repeatable gain
from the patch under manual tuning.

[Per-request timings](stage-1.csv) | [Run instructions](README.md) | [Patch](https://github.com/akruglikov/PolyStrata/commit/ab10fb7c8c25e92021cce9198104cde6fb791960)

## Before and after

| Build and settings | CSV labels | Decode tokens/s | Seconds per 12 requests | Median first token in ms, short / long first / long cached |
|---|---|---:|---:|---:|
| .16 installed, first run | release16 | 35.25 | 77.88 | 796 / 5353 / 204 |
| .16 installed, repeat | repeat16 | 54.89 | 49.93 | 397 / 3883 / 158 |
| .18 stock, auto | base18, baseB | 56.20 | 54.34 | 386 / 4179 / 1290 |
| .18 patched, auto | small18, smallB | 57.97 | 51.53 | 390 / 4025 / 1249 |
| .18 stock, tuned | profile18 | 59.14 | 48.63 | 359 / 3820 / 1292 |
| .18 patched, tuned | tune18, tuneB | 59.46 | 49.58 | 348 / 3897 / 1270 |

With automatic swap limits the patch gained 3.15% in decode throughput.
Tuning alone gained 5.23% in one run and gave the shortest total request time.
Cached long prompts took much longer to start on both .18 builds than on .16.

### Decode tokens per second by prompt

| Prompt | Stock auto | Patched auto | Stock tuned | Patched tuned | Patched tuned vs stock auto |
|---|---:|---:|---:|---:|---:|
| Code | 61.58 | 63.61 | 68.56 | 70.17 | +13.95% |
| Russian text | 56.09 | 59.80 | 60.25 | 60.26 | +7.43% |
| JSON (`data`) | 50.64 | 51.64 | 46.41 | 46.22 | -8.74% |
| Long log | 57.61 | 58.17 | 67.11 | 67.60 | +17.34% |

JSON was fastest with the patch and automatic settings. Both tuned builds slowed down on JSON.

## Test conditions

- Windows, NVIDIA RTX 5060 Ti 16 GB, PCIe 3.0 x8, Xeon E5-1650 v4, 128 GB RAM.
  Qwen4-35B-A3B UD-Q4_K_XL, q8_0 KV cache, 6 threads, locked experts, 1280 MiB VRAM reserve.
- Both .18 builds used [v0.2.20-poly.18](https://github.com/simplexai-labs/PolyStrata/releases/tag/v0.2.20-poly.18)
  (`1d358f5`), SM 120 and the same expert cache profile. The installed .16 used its own binary and profile.
  Patched runs set `STRATA_POLY_SMALL_SWAP=1`. Auto selected 9 swaps in the first pair and 8 in the second.
  Tuned runs set `--expert-swaps 4 --draft-cache-boost 3` together.
- Nine fresh processes used stdin, a 64-token warmup and three rounds of four prompts each.
  Each response produced 192 tokens at temperature 0 and seed 42, for 108 measured requests and 20,736 tokens.
  The longest input was 3,594 tokens, with 3,593 reused on repeats. The configured 1,048,576-token
  context limit was never exercised in full.
- Decode throughput is `1000 * sum(n) / sum(decode_ms)`. Request time is `sum(total_ms) / 1000`
  divided by the number of launches for the row. It includes prompt processing and excludes loading,
  warmup and probes. Percentages use unrounded values. Each configuration has only one or two launches.

## Correctness and limits

The first 1,000 synthetic prefix comparisons all passed. At 9 slots, CPU selection and sorting
averaged 188.89 microseconds before the patch and 103.20 after it across two series of 1,500 iterations.
This excludes pairing, GPU transfers and generation.

All 24 short known-answer probes passed across eight runs. The first .16 run had no probes.
Only 4 of 24 full completions matched exactly between stock auto .18 and the tuned fork.
Repeating stock auto .18 matched 3 of 12 completions. Full answer quality was not evaluated.

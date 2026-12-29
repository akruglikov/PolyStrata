# Stage 12 | CPU down projection on the RTX 5060 Ti host

**Leave activation reuse off by default.** The CPU fixture took 3.57–6.06%
less time. Model throughput rose from 60.78 to 63.15 tokens/s (+3.88%),
but only two pairs improved. Russian tasks lost 1.86% and the overall
gain fell to 0.36% when excluding pair C as a sensitivity check.

[Request data](stage-12.csv) · [CPU timings](stage-12-cpu.csv) · [Code](../../engine/src/poly/cpu_experts.cpp)

## CPU change

Set `STRATA_POLY_DOWN_REUSE=1` to try the change. It defaults to off.
It applies to 2,048 × 512 experts with Q5_K or Q6_K down weights. For the
IQ8 path the worker builds its list of activation pointers once for the
output rows in a task. For a single dense use with no four-row kernel it
keeps one pointer and writes each dot product to the same output column.
The existing reduction still combines expert contributions in input order.

## Local checks

A wider version of the [CPU fixture](cpu_down_bench.cpp) compared both
settings against the [previous build](https://github.com/akruglikov/PolyStrata/commit/0aacf2bae68547c6ba93a8e8749ddfb76f90a68d).
The fixture used 1, 2, 3, 6, 8, 15 and 17 rows, two quantization pairs,
16/32/64 output rows per task, and IQ8 off and on. All 168 output checksums
matched. Only synthetic inputs on this host were checked for bitwise equality.
To repeat the wider check, use these row counts in the fixture's loop,
expand the expert array to 34 entries and use two timed calls after hashing.

For timing we used the unmodified fixture on six workers with IQ8 enabled
and a minimum of two uses, 16 output rows per task and 512 calls per case.
Both settings used the same executable. Six pairs started with the switch
off, on, on, off, off, on respectively. Each cell shows the median across
six launches. Lower times are better.

| Gate/up | Down | Rows | Before (µs) | After (µs) | Change | Faster pairs |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Q4_K | Q6_K | 1 | 200.73 | 189.66 | -5.51% | 5/6 |
| Q4_K | Q6_K | 3 | 428.32 | 402.35 | -6.06% | 5/6 |
| Q4_K | Q6_K | 6 | 736.49 | 709.03 | -3.73% | 5/6 |
| Q5_K | Q5_K | 1 | 179.02 | 172.62 | -3.57% | 4/6 |
| Q5_K | Q5_K | 3 | 387.92 | 364.65 | -6.00% | 5/6 |
| Q5_K | Q5_K | 6 | 718.68 | 680.59 | -5.30% | 5/6 |


## Model comparison

We used the [stage 11 vocabulary](STAGE-11.md), a budget of 11,000 MiB
to reduce sensitivity to other VRAM users, and the same release executable
for all eight launches. Only `STRATA_POLY_DOWN_REUSE` varied. All runs
started with 3,966 resident experts, MTP window 8 and threshold 0.48.
No expert cache growth was reported.

The six tasks ran three times per launch, for 144 requests and 27,648
measured tokens. Each letter denotes adjacent launches. Rates divide
total tokens by total decode time. TTFT is median time to first token.
Percent changes use unrounded values.

| Task | Reuse off | Reuse on | Change | Pair A | Pair B | Pair C | Pair D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 60.78 | 63.15 | +3.88% | +3.08% | -1.54% | +14.29% | -0.21% |
| All Russian | 66.98 | 65.73 | -1.86% | +3.05% | -6.94% | -1.82% | -1.06% |
| B-tree | 71.28 | 65.39 | -8.27% | +4.33% | -24.78% | -3.26% | -3.24% |
| Story | 58.69 | 58.49 | -0.33% | -1.51% | +4.50% | -3.15% | -0.80% |
| Itinerary | 72.87 | 75.48 | +3.58% | +7.81% | +4.66% | +1.47% | +0.85% |
| Python | 66.45 | 68.43 | +2.99% | +3.56% | +1.22% | +2.30% | +4.90% |
| JSON | 41.45 | 48.35 | +16.65% | +3.27% | +4.93% | +60.62% | -3.48% |
| Long log | 67.83 | 71.00 | +4.67% | +2.44% | +4.46% | +10.01% | +1.93% |

| Metric | Reuse off | Reuse on |
| --- | ---: | ---: |
| Tokens/s | 60.78 | 63.15 |
| Mean seconds for 18 requests | 68.55 | 66.36 |
| Short TTFT (ms) | 345.21 | 341.65 |
| First long TTFT (ms) | 3,682.45 | 3,682.97 |
| Cached long TTFT (ms) | 1,280.54 | 1,278.53 |
| Draft acceptance (%) | 69.68 | 70.11 |
| Expert cache hits (%) | 75.26 | 75.40 |

Pair C was unusually sensitive to JSON throughput (29.35 vs 47.15
tokens/s). The headline and tables include every request. Across pairs
A, B and D the rates were 63.19 vs 63.42 tokens/s. Across all four pairs
excluding only the JSON task they were 67.04 vs 67.26 (+0.33%).
Python, itinerary and long log improved in all four pairs.

All 32 short probes passed. Only 8/72 paired completions matched token
for token. Different generated text and system load can affect timing.

## Reproduction

Use the [stage 5 setup](STAGE-5.md#reproduction). Set `$repo` to the
checkout and `$newForkExe` to the rebuilt executable with the same expert
profile. Keep at least 12,100 MiB of VRAM free before each launch.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$vocab = (Resolve-Path "$repo/terminal/data/draft_vocab_cyrillic.bin").Path
$names = "offA","onA","onB","offB","onC","offC","offD","onD"
foreach ($label in $names) {
    $env:STRATA_POLY_DOWN_REUSE = if ($label.StartsWith("on")) { "1" } else { "0" }
    python -B "$scripts/measure.py" $label $newForkExe $config --tools $tools --more-ru --extra --expert-swaps 4 --draft-cache-boost 3 --max-vram-mib 11000 --draft-vocab-file $vocab
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

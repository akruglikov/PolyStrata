# Stage 5 | Updating the RTX 5060 Ti fork

**The merged fork reached 60.76 tokens/s versus 56.68 for upstream main
(+7.19%).** Compared with the previous fork (60.39 tokens/s), the change
was +0.62%. The two blocks disagree on the direction of that small change.
Use the merged revision as the baseline for further work.

[Per-request data](stage-5.csv) · [Previous fork](https://github.com/akruglikov/PolyStrata/tree/rtx5060ti-poly18-stage4) · [Merge](https://github.com/akruglikov/PolyStrata/commit/cc34a0f9c81c6c418fb9f7926107e3bd89fa3295)

## What changed

The merge brings in 124 upstream commits and preserves the eight previous
fork commits. The two header conflicts in `engine.cpp` and `main.cpp` retain
both sets of includes. The third conflict in `main.cpp` keeps the ranker
snapshot alongside upstream decode tracing. The expert selection test passed
1,000 cases, the host KV clearing test passed, and both ranker modes returned
matching expert-pair checksums in six synthetic scenarios.

## Controlled comparison

Four builds ran on 29 December 2026 on the [stage 1 machine](RESULTS.md#test-conditions)
with the same Qwen4-35B-A3B UD-Q4_K_XL weights, Q8_0 KV, six CPU threads,
locked experts, NVIDIA RTX 5060 Ti 16 GB and Windows. All used MSVC Release
with CUDA SM120 and the same expert profile. The two .18 binaries match
their stored benchmark hashes. The .18 fork uses the [stage 3 engine](https://github.com/akruglikov/PolyStrata/commit/621f8dea099a61725bcdf3042e74a6a451208699)
retained in the stage 4 snapshot. Both new binaries were built from separate
commits using the same build directory and flags.

| Build | Source | CSV labels | Bounded selector |
|---|---|---|---|
| .18 stock | [1d358f5](https://github.com/simplexai-labs/PolyStrata/commit/1d358f5cc985e559ff9ec0517c23836cb659e4a5) | oldstock1, oldstock2 | No |
| .18 fork | [9239b20](https://github.com/akruglikov/PolyStrata/commit/9239b209a77fb086f556ead695310c6609cb82cf) | oldfork1, oldfork2 | Yes |
| main stock | [365b99f](https://github.com/simplexai-labs/PolyStrata/commit/365b99f623954cbd224b4e5f925dcfd97a1faa99) | newstock1, newstock2 | No |
| main fork | [cc34a0f](https://github.com/akruglikov/PolyStrata/commit/cc34a0f9c81c6c418fb9f7926107e3bd89fa3295) | newfork1, newfork2 | Yes |

The fork columns enable only the stage 1 bounded selector. The four builds
use the background ranker, normal KV restores and standard draft vocabulary.
The [Cyrillic list](STAGE-4.md) was excluded so its effect would stay separate.
All use four swaps, draft cache boost 3 and a per-model 11,000 MiB limit.
The same limit held 3,967 experts on .18 and 3,966 on main. Each process
reused 3,593 prompt tokens on both repeated long requests. Logs confirmed
bounded ranking on both fork builds in both blocks.

Each process used a 64-token warmup followed by three rounds of the
[same six tasks](measure.py) with temperature 0, seed 42 and 192 output
tokens per request. The second block ran in reverse order. The totals
cover 144 requests and 27,648 output tokens. Half were in Russian.

## Before and after

Decode throughput divides generated tokens by total decode seconds.
Request time includes prompt processing and excludes loading, warmup and
correctness probes. TTFT is the median time to the first token.
Draft acceptance and expert cache hit rates are ratios of summed counts.

| Metric | .18 stock | .18 fork | main stock | main fork |
| --- | ---: | ---: | ---: | ---: |
| Decode tokens/s | 56.29 | 60.39 | 56.68 | 60.76 |
| Mean seconds per 18 requests | 73.09 | 68.62 | 72.60 | 68.24 |
| Short TTFT (ms) | 353.33 | 330.73 | 352.12 | 330.06 |
| First long TTFT (ms) | 3,722.55 | 3,690.66 | 3,713.23 | 3,765.11 |
| Cached long TTFT (ms) | 1,292.62 | 1,294.32 | 1,137.83 | 997.06 |
| Draft acceptance (%) | 65.24 | 65.26 | 64.92 | 66.38 |
| Expert cache hits (%) | 75.54 | 75.59 | 75.49 | 74.89 |

### Decode tokens/s by task

The last two columns compare the two forks across the update and compare
the merged fork against the same upstream revision. Percentages use
unrounded rates.

| Task | .18 stock | .18 fork | main stock | main fork | Fork update | Patch on main |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 56.29 | 60.39 | 56.68 | 60.76 | +0.62% | +7.19% |
| All Russian | 58.10 | 62.52 | 59.00 | 63.17 | +1.04% | +7.08% |
| B-tree | 59.97 | 64.73 | 61.73 | 67.95 | +4.96% | +10.07% |
| Story | 52.05 | 56.05 | 53.78 | 55.81 | -0.44% | +3.78% |
| Itinerary | 63.51 | 68.06 | 62.29 | 67.33 | -1.07% | +8.09% |
| Python | 62.42 | 62.69 | 61.75 | 62.44 | -0.39% | +1.12% |
| JSON | 44.19 | 47.83 | 44.48 | 48.73 | +1.88% | +9.55% |
| Long log | 61.30 | 68.88 | 61.25 | 67.91 | -1.41% | +10.87% |

### Effect of each change

| Comparison | First block | Reverse block | Combined | Identical full answers out of 36 |
|---|---:|---:|---:|---:|
| .18 stock → .18 fork | +13.04% | +1.76% | +7.28% | 4 |
| .18 stock → main stock | +6.68% | -4.98% | +0.70% | 1 |
| main stock → main fork | +9.37% | +5.20% | +7.19% | 5 |
| .18 fork → main fork | +3.23% | -1.77% | +0.62% | 3 |

### Individual launches

| Label | Decode tokens/s | Seconds per 18 requests | Experts in VRAM at load | Initial MTP threshold |
|---|---:|---:|---:|---:|
| oldstock1 | 54.56 | 75.19 | 3967 | 0.48 |
| oldfork1 | 61.67 | 67.40 | 3967 | 0.48 |
| newstock1 | 58.20 | 70.94 | 3966 | 0.48 |
| newfork1 | 63.66 | 65.29 | 3966 | 0.48 |
| newfork2 | 58.11 | 71.20 | 3966 | 0.48 |
| newstock2 | 55.24 | 74.27 | 3966 | 0.48 |
| oldfork2 | 59.16 | 69.83 | 3967 | 0.48 |
| oldstock2 | 58.13 | 70.99 | 3967 | 0.48 |

### Interpretation and next step

The merged fork beat upstream main in both blocks. Its largest pooled gains
were on the long log (+10.87%) and the Russian B-tree explanation (+10.07%).
Python gained only 1.12%. With two launches per build and varying output
tokens, these are workload measurements. They cannot isolate kernel speed.

Updating the fork cut median cached long-prompt TTFT from 1,294 to 997 ms
(four observations per build). First-use long TTFT rose from 3,691 to 3,765 ms
(two observations per build). Long-log decode also slowed by 1.41%.
Repeat the [CPU expert profile](STAGE-3.md) on the merged engine before
changing expert execution. Keep first-use and cached prompts separate.

### Correctness and repeatability


All 32 short probes passed (arithmetic, identifier copy, JSON and Russian word copy). Repeat launches of the same binary matched on 1/18, 3/18, 2/18, 0/18 full
answers in build order. Token equality measures repeatability. The short checks
do not assess the quality of longer answers.

## Reproduction

Follow the [benchmark setup](README.md) and use a fresh output directory.
Point the four executable variables at the builds above. Put the same profile
beside each executable. Use the merged fork's scripts with all four binaries.

```powershell
$env:STRATA_POLY_SYNC_RANK = "0"
$env:STRATA_POLY_SWAP_PROFILE = "0"
$env:STRATA_POLY_ZERO_STAGED_Q8 = "0"
$bins = @{oldstock=$oldStockExe; oldfork=$oldForkExe; newstock=$newStockExe; newfork=$newForkExe}
$names = "oldstock1", "oldfork1", "newstock1", "newfork1", "newfork2", "newstock2", "oldfork2", "oldstock2"
foreach ($label in $names) {
    $key = $label.Substring(0, $label.Length - 1)
    $env:STRATA_POLY_SMALL_SWAP = if ($key.EndsWith("fork")) { "1" } else { "0" }
    $exe = $bins[$key]
    python -B "$scripts/measure.py" $label $exe $config --tools $tools --more-ru --extra --expert-swaps 4 --draft-cache-boost 3 --max-vram-mib 11000
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

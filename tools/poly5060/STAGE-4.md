# Stage 4 | Draft vocabulary and foreground ranking on RTX 5060 Ti

**Use the Cyrillic draft list for Russian-heavy workloads on this setup.**
It raised Russian throughput from 59.04 to 64.09 tokens/s (+8.56%) and
draft acceptance from 65.54% to 74.61%. JSON throughput fell by 6.35%.
The standard vocabulary and background ranker remain the defaults.

[Per-request timings](stage-4.csv) | [Prior profiling](STAGE-3.md) | [Vocabulary coverage](DRAFT-VOCAB.md)

## Conditions

On 29 December 2026, six fresh processes ran the [same Qwen4 model and hardware](RESULTS.md#test-conditions)
on the [stage 3 engine](https://github.com/akruglikov/PolyStrata/commit/621f8dea099a61725bcdf3042e74a6a451208699).
The baseline uses the background ranker and standard MTP vocabulary.
One variant changes only the ranker, the other changes only the draft
vocabulary. All use the bounded selector, four expert swaps, draft cache
boost 3, MTP window 8 and the normal KV restore path. Profiling and GPU
sampling are off. The per-model ceiling is 11,000 MiB. Each
launch reported 3,967 of 10,496 experts in VRAM and an initial MTP
threshold of 0.48. Both Cyrillic runs confirmed the indexed 58,963-row list.
The standard path uses a 131,072-row prefix.

Each process warmed up with 64 tokens, then ran three rounds of six prompts
in order. The four original tasks are joined by a Russian short story and
a seven-day itinerary. Each answer used 192 generated tokens at temperature
0 and seed 42. This gives 108 measured requests and 20,736 output tokens.
Russian tasks account for half of the output. The [stage 3 measurements](STAGE-3.md)
used a different prompt mix and automatic memory budgeting. Compare variants
within this table.

## Results

Throughput divides all measured output tokens by total decode seconds. Request
time includes prompt processing and excludes loading, warmup and answer probes.
TTFT is the median time to the first token. The long prompt used 3,594 tokens
and reused 3,593 on repeats. Draft acceptance divides accepted proposals by
all proposals. Each mode has two independent launches.

| Metric | Async, standard | Foreground, standard | Async, Cyrillic |
|---|---:|---:|---:|
| Decode tokens/s | 57.48 | 59.17 | 59.37 |
| Speed vs baseline | Baseline | +2.94% | +3.28% |
| Mean seconds per 18 requests | 71.67 | 69.86 | 70.01 |
| Short TTFT (ms) | 353.94 | 329.08 | 350.95 |
| Initial long TTFT (ms) | 3,687.10 | 3,701.71 | 3,733.95 |
| Cached long TTFT (ms) | 1,284.81 | 1,318.47 | 1,346.15 |
| Draft acceptance (%) | 65.93 | 65.22 | 68.22 |
| Expert cache hit rate (%) | 75.63 | 75.37 | 75.08 |

### By task

| Task | Baseline tok/s | Foreground tok/s | Cyrillic tok/s | Cyrillic vs baseline | Draft acceptance, baseline → Cyrillic |
|---|---:|---:|---:|---:|---:|
| B-tree in Russian | 60.76 | 62.51 | 66.86 | +10.03% | 63.79% → 73.06% |
| Russian story | 53.14 | 56.22 | 56.07 | +5.51% | 66.05% → 70.43% |
| Russian itinerary | 64.34 | 65.51 | 71.33 | +10.86% | 67.03% → 80.30% |
| All Russian | 59.04 | 61.16 | 64.09 | +8.56% | 65.54% → 74.61% |
| Python | 58.33 | 62.25 | 60.69 | +4.04% | 68.42% → 69.41% |
| JSON | 49.05 | 46.40 | 45.94 | -6.35% | 59.29% → 54.79% |
| Long log | 62.39 | 67.89 | 62.47 | +0.14% | 74.94% → 77.00% |

### Individual launches in order

| Label | Mode | All tok/s | Russian tok/s | Seconds for 18 requests |
|---|---|---:|---:|---:|
| base1 | Async, standard | 55.64 | 57.95 | 73.81 |
| main1 | Foreground, standard | 59.16 | 60.33 | 69.86 |
| cyr1 | Async, Cyrillic | 57.78 | 62.84 | 71.71 |
| cyr2 | Async, Cyrillic | 61.05 | 65.39 | 68.32 |
| main2 | Foreground, standard | 59.19 | 62.02 | 69.86 |
| base2 | Async, standard | 59.46 | 60.16 | 69.53 |

The Russian advantage held in both pairs. Draft acceptance rose from
65.19% to 74.95% in the first pair and from 65.90% to 74.27% in the
second. The mean time per Russian request fell from 3.59 to 3.34 seconds.
Median Russian first-token latency changed from 353.9 to 356.3 ms.
The mean JSON request took 4.51 seconds with the list versus 4.24 seconds
with the baseline. The effect depends on the workload.

Foreground ranking gained 2.94% overall in this series. It was slightly
slower than the second baseline, and the [profiled comparison](STAGE-3.md)
went the other way. Between-launch variation is larger than either overall
gain. Three repeated Russian prompts are a small sample. The combined effect
of changing both options was not tested.

### Output checks

All 24 short checks passed, covering addition, copying an identifier,
fixed JSON and copying a Russian word with the letter ё.
Across paired launches, the foreground mode matched 3/36 full completions
and the Cyrillic mode matched 3/36 against the corresponding baseline.
The two baselines matched 3/18. These counts show repeatability.
They do not score the quality of the longer answers.

## Reproduce

Follow [the setup instructions](README.md). Use a new working directory,
the same compiled binary and a local checkout in `$repo`. Leave
`--draft-vocab` unset. Both Cyrillic runs must log `58963/248320 rows`
for the indexed draft head. The target output weights stay unchanged.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "1"
$env:STRATA_POLY_ZERO_STAGED_Q8 = "0"
$env:STRATA_POLY_SWAP_PROFILE = "0"
$scripts = Join-Path $repo "tools/poly5060"
$vocab = (Resolve-Path "$repo/terminal/data/draft_vocab_cyrillic.bin").Path
$names = "base1", "main1", "cyr1", "cyr2", "main2", "base2"
foreach ($name in $names) {
    $env:STRATA_POLY_SYNC_RANK = if ($name.StartsWith("main")) { "1" } else { "0" }
    $flags = @("--expert-swaps", "4", "--draft-cache-boost", "3", "--max-vram-mib", "11000")
    if ($name.StartsWith("cyr")) { $flags += @("--draft-vocab-file", $vocab) }
    python -B "$scripts/measure.py" $name $modified $config --tools $tools --more-ru --extra @flags
    if ($LASTEXITCODE) { throw "Measurement failed" }
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
```

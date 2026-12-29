# Stage 22 | RTX 5060 Ti recommendation and fixed expert cache control

## Recommended profile

Use the [tuned argument helper](tuned.ps1) with the regular fork build
for Russian and mixed Qwen4 workloads on the tested RTX 5060 Ti 16 GB and
Xeon E5-1650 v4. The [usage example](STAGE-21.md#use-the-measured-settings)
keeps the original configuration intact. Use the Cyrillic draft vocabulary,
a 12,500 MiB budget when at least 13,600 MiB is free, eight expert swaps,
seven CPU threads and draft cache boost 3. Keep the automatic MTP threshold
and leave experimental overrides unset. See [stage 17](STAGE-17.md) for the
11,000 MiB profile.

The [first suite](STAGE-20.md) and [independent suite](STAGE-21.md)
show why the settings are useful. Below, each column pools tokens and
decode time across the same two suites, with dynamic expert caching.
Stock uses the default draft vocabulary, four swaps and six threads.
Stock tuned and fork tuned use the same recommended profile. The final
column compares the two builds directly.

| Workload | Requests per build/profile | Stock | Stock tuned | Fork tuned | Stock tuned vs stock | Fork tuned vs stock | Fork tuned vs stock tuned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 144 | 62.15 | 68.35 | 69.72 | +9.97% | +12.18% | +2.01% |
| Russian | 72 | 63.57 | 73.25 | 74.47 | +15.22% | +17.15% | +1.68% |
| Python | 24 | 68.28 | 68.79 | 70.24 | +0.75% | +2.88% | +2.11% |
| JSON | 24 | 50.22 | 56.79 | 59.41 | +13.09% | +18.30% | +4.61% |
| Long | 24 | 67.64 | 68.12 | 68.01 | +0.72% | +0.56% | -0.16% |
| Cached | 16 | 68.52 | 68.37 | 67.62 | -0.22% | -1.31% | -1.10% |

Throughput is in tokens/s. The fork with the profile beat the control in
all eight blocks. With the profile held constant the fork won five of
eight blocks. The smaller difference between builds may reflect cache
placement, different output sequences and run-to-run variation. The two
suites cover twelve prompts, with repeats. They do not establish a speedup
for every workload.

Compared with the control, the tuned fork cut mean time to the 32nd token
by 49.5 ms and time to complete 192 tokens by 342.5 ms. On Russian prompts
the savings were 76.7 ms and 442.6 ms, with only 0.8 ms saved at the first
token. For cached long prompts, completion took 35.0 ms longer on average.

The [CPU reuse experiment](STAGE-12.md), [draft quantization](STAGE-13.md)
and [MTP override](STAGE-19.md) stay off. Removing experimental code from
the build [lost speed in stage 15](STAGE-15.md). Retaining the regular build
lets the deployment profile stay separate from diagnostic settings.

## Local API check

The local deployment used the server from [2efb890](https://github.com/akruglikov/PolyStrata/commit/2efb890f55b735713d319120c4daf91cef78b1fe)
and the engine binary verified by SHA-256 against the stage 21 fork runs.
The model ID and 1,048,576-token context setting stayed unchanged. The
running process used the recommended arguments and loaded 4,715 routed
experts into VRAM. Engine startup took 42.9 seconds.

Health and model discovery passed. The chat completions endpoint returned
the expected integer and Russian word with thinking disabled and temperature
zero. The first cold probe spent 12.0 seconds reading 41 tokens. After both
probes, the Russian B-tree prompt from [stage 20](STAGE-20.md) took 396 ms
to read and 2,440 ms to generate 192 tokens (78.7 tokens/s). This single
warm request checks deployment only. There was no paired HTTP baseline.

The regular launcher found the same process. After an explicit unload,
the server stayed healthy and the engine released GPU memory. The previous
installation remains available for rollback.

## Fixed expert cache control

The fork reached **49.12 vs 46.69 tokens/s** (+5.20%) at the same
fixed expert placement. It won both blocks (+4.18%, +6.22%). Both
builds were substantially slower than with the dynamic profile in
stage 21. The small control gives evidence for a build difference
under these conditions. It does not isolate a specific code change
or establish a 5.20% gain with the recommended settings.

This diagnostic checks repeatability when expert placement is held fixed.
The [engine](../../engine/src/poly/engine.cpp) forces zero swaps and disables
cache resizing when `STRATA_GPU_EXPERTS` is set. We chose 4,352 experts to
fit below the smallest initial cache in either preceding suite. The flag
overrides the usual swap count and changes the workload. This control cannot
measure the effect of active swapping. Keep it unset in normal use.

The four launches ran in stock, fork, fork, stock order. Each used
the [stage 21 prompts](measure.py), 7 threads, the Cyrillic vocabulary,
MTP window 8 and initial threshold 0.47. All reported the same cache set
fingerprint `6f29bea47e77d2b7`. All 16 probes passed.

With fixed placement, 30/36 paired outputs agreed on the first 32 tokens,
but only 4/36 agreed on all 192. Across the two stock runs 0/18 outputs
matched completely. Across the two fork runs 4/18 matched. Even with
identical expert placement, the generated continuations can differ.
The probes check simple correctness and cannot establish equal answer
quality.

| Task | Stock | Fork | Decode change | Identical responses |
| --- | ---: | ---: | ---: | ---: |
| All | 46.69 | 49.12 | +5.20% | 4/36 |
| All Russian | 40.21 | 42.55 | +5.82% | 0/18 |
| Sea breeze | 42.20 | 45.57 | +7.98% | 0/6 |
| Story | 34.25 | 36.77 | +7.35% | 0/6 |
| Photography | 46.06 | 46.81 | +1.64% | 0/6 |
| Python | 74.67 | 75.25 | +0.79% | 0/6 |
| JSON | 38.66 | 40.43 | +4.56% | 1/6 |
| Long input | 68.27 | 73.36 | +7.46% | 3/6 |


[Latency differences](latency.py) use fork minus stock, in milliseconds.
Negative values mean less waiting. Each prompt was measured three times
per launch. The [72 measured requests](stage-22.csv) exclude warm-up and
correctness checks.

| Task | Pairs | Decode change | First (ms) | 32 (ms) | 64 (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 36 | +5.20% | -9.5 | -37.9 | -67.9 | -212.7 | 27 |
| Russian | 18 | +5.82% | -6.0 | -41.7 | -80.1 | -268.5 | 15 |
| Python | 6 | +0.79% | -12.5 | -15.4 | -5.1 | -32.2 | 3 |
| JSON | 6 | +4.56% | -28.4 | -50.0 | -92.4 | -245.2 | 5 |
| Long first | 2 | +0.63% | +10.4 | +12.9 | +25.5 | -6.2 | 1 |
| Long cached | 4 | +10.96% | -2.6 | -61.2 | -117.1 | -286.6 | 3 |

## Reproduction

Use the [same builds and configuration](STAGE-21.md#reproduction) and an
empty output directory. Run the checks in a fresh PowerShell session.

```powershell
$env:STRATA_POLY_SMALL_SWAP = "0"
$env:STRATA_POLY_DOWN_ROWS = "16"
$env:STRATA_POLY_DOWN_REUSE = "0"
$env:STRATA_POLY_SYNC_RANK = "0"
$env:STRATA_POLY_SWAP_PROFILE = "0"
$env:STRATA_POLY_ZERO_STAGED_Q8 = "0"
$env:STRATA_POLY_MTP_CPU_SCALE = $null
$names = "fastA","fork87A","fork87B","fastB"
$env:STRATA_GPU_EXPERTS = "4352"
try {
    foreach ($label in $names) {
        $flags = @(& "$scripts/profile.ps1" -BudgetMiB 12500 -ExpertSwaps 8)
        $exe = if ($label.StartsWith("fork")) { $newForkExe } else { $newStockExe }
        python -B "$scripts/measure.py" $label $exe $config --tools $tools --holdout --cpu-threads 7 --extra @flags
        if ($LASTEXITCODE) { throw "Measurement failed" }
    }
} finally {
    $env:STRATA_GPU_EXPERTS = $null
}
python -B "$scripts/report.py" @names --csv timings.csv
python -B "$scripts/checks.py" $config --tools $tools @names
python -B "$scripts/prefix.py" . fast fork87 --blocks AB
```

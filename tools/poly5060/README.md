[Stage 32](STAGE-32.md) measures GPU waits for Qwen4 CPU expert results on two fixed recordings.

[Stage 31](STAGE-31.md) checks step latency and short Python responses with two MTP windows.

[Stage 30](STAGE-30.md) checks shorter MTP chains with reversed launch order on the installed Qwen4 engine.

[Stage 29](STAGE-29.md) measures two CPU worker spin budgets on a fixed Qwen4 answer.

[Stage 28](STAGE-28.md) measures Qwen4 verification time by window width and compares MTP limits of eight and three.

[Stage 27](STAGE-27.md) tests how quickly the Qwen4 expert cache should adapt to recent tokens in single-sequence serving.

[Stage 26](STAGE-26.md) measures CUDA expert swaps with a permanent pinned copy of each routed expert.

[Stage 25](STAGE-25.md) compares CPU activation reuse, expert profiles, draft policies and warmup on Qwen4. It adds controlled token replay.

[Stage 24](STAGE-24.md) separates the effect of the VRAM budget from the latency settings and tests more expert swaps.

[Stage 23](STAGE-23.md) measures a lower-latency Qwen4 profile on the RTX 5060 Ti 16 GB.

# Small expert swap lists on CUDA

Set STRATA_POLY_SMALL_SWAP=1 in the engine process to try bounded selection.
Unset it to use the upstream selection code. This switch affects the async
ranker and its foreground fallback. It does nothing when more than 16 slots
are free, swaps are disabled, or the engine bypasses these ranking paths.

For k free slots, the caller uses at most k entries from each list, including
the combined victims of both passes. The selector retains the best k per
trade class and list. It compares recent usage first, breaking ties by prior,
layer and expert exactly as the existing prefix sort does. The engine still
sorts and pairs these candidates. Nothing changes in model precision, attention,
expert routing, or the number of available swaps. The limit applies to list
length. Reused vectors may keep allocations from a previous larger pass.

On shutdown, the async ranker logs bounded call counts for the worker and main
thread. These counts include speculative work. Only the async hits count
results actually used by the foreground path.

## Checks

Build test_rank.cpp as C++17 in Release mode. Run it from a scratch directory.
It checks the sorted candidate prefixes for 1,000 synthetic cases with ties,
different trade classes, absent priors, draft boosts, and budgets of 0 to 16.
Its timings measure list selection and ordering only. They exclude the pairing
loop, transfers, and generation.

For a local comparison, use a fresh working directory for the results. Supply
the same Qwen4 engine config, tokenizer tools directory, and model for both
runs. Put the appropriate profile next to each engine in profiles/. Set the
CUDA DLL search path and stop other GPU workloads before measuring.
Example commands in PowerShell with local paths assigned to the variables

    $env:STRATA_POLY_SMALL_SWAP = "0"
    python -B "$scripts/measure.py" stock $original $config --tools $tools
    $env:STRATA_POLY_SMALL_SWAP = "1"
    python -B "$scripts/measure.py" bounded $modified $config --tools $tools
    python -B "$scripts/report.py" stock bounded --csv comparison.csv
    python -B "$scripts/checks.py" $config --tools $tools stock bounded

The runner writes a log and a JSONL file under each label, refusing to
overwrite either. JSONL includes local paths, all STRATA_* variables,
prompt hashes, timing fields, and generated token IDs. Keep raw files local.
Use --extra at the end of the measure.py command to pass runtime switches.

Throughput is total generated tokens divided by total engine decode time.
Wall time sums the times from submitting each measured request to DONE.
Neither includes loading, the 64-token warmup, or final answer probes.
The long prompt is processed once and then normally restored from cache.
Report its first and repeated latencies separately. Different CPU and GPU
expert placements can change greedy completions. Compare token IDs and
the short known answers separately.

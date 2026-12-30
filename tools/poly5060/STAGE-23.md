# Stage 23 | Qwen4 latency on the RTX 5060 Ti

The candidate completed the 48 measured requests in **151.47 s vs 175.79 s**
and decoded **71.82 vs 64.93 tokens/s** (+10.6% pooled). It cut the median
wait for the first token of a repeated long prompt from **980 to 133 ms**.
It won all four pairs on total request time and decode throughput. Per-pair
throughput gains ranged from 3.5% to 19.3%. JSON throughput fell in two
pairs. The short-prompt latency change is inconclusive.

To try it on the tested setup, use [tuned.ps1](tuned.ps1) with
`-BudgetMiB 13750` and pass the [15 overrides](latency-env.json) to the
engine process. The helper requires 14,850 MiB free before launch. The
lowest free VRAM sample across the four paired candidate runs was 866 MiB,
down from 1,658 MiB for the control. For more headroom, use the unchanged
12,500 MiB default with the overrides unset. Restart the engine when changing
profiles. Leave the default in place for untested workloads.

## Paired results

| Metric | Control | Candidate | Mean paired change [95% CI] |
|---|---:|---:|---:|
| Tokens/s | 64.93 | 71.82 | +10.8% [+0.2, +21.3] |
| Russian tokens/s | 66.92 | 75.10 | +12.3% [+0.8, +23.9] |
| Python tokens/s | 67.83 | 77.99 | +15.2% [-7.2, +37.6] |
| JSON tokens/s | 55.30 | 60.14 | +10.5% [-22.3, +43.4] |
| Long prompt tokens/s | 67.74 | 70.69 | +4.5% [-3.4, +12.4] |
| Short TTFT (ms) | 363.69 | 340.65 | -5.8% [-15.7, +4.0] |
| First long TTFT (ms) | 3560.77 | 2303.74 | -36.6% [-40.0, -33.2] |
| Restored long TTFT (ms) | 980.31 | 133.40 | -86.3% [-88.6, -84.1] |
| Total request time (s) | 175.79 | 151.47 | -13.7% [-21.1, -6.3] |

The two middle columns pool tokens and decode time, take the median time to
first token (TTFT), or sum request times. The last column averages four
paired changes, each computed as 100 × (candidate/control − 1). Intervals use
Student's t with three degrees of freedom. They are approximate with such a
small sample. The requests within a process share a cache and are not
independent trials.

B and C used the holdout suite (3,651 tokens in the long input). D and E
used the original extended Russian suite (3,594 tokens). Each suite ran in
both orders. Each process warmed up once, then ran six prompts twice with
192 generated tokens per request, temperature zero, seed 42 and an empty
thinking block. The second long request reused all but one input token.
Request time excludes loading, warmup and probes. Mean load times were
30.8 s and 31.6 s respectively.

The candidate initially held 5,202–5,234 routed experts in VRAM, up from
4,715. The pooled hit rate rose from 81.87% to 85.33%. All 32 known-answer
probes in the paired runs passed (arithmetic, copying a code, JSON and a
Russian word). Only 3 of 48 paired generations matched token for token.
The probes do not establish equal quality, performance with reasoning
enabled or correctness of complete programs.

## Test setup

The control uses the [stage 22 profile](STAGE-22.md) with the normal
dynamic expert cache. Both sides used the same installed CUDA build
(SHA-256 `cf45205d6bd984f3c29ccd417ee6c7ded937ede3e3c1855b143ee6c93b2ade62`),
Qwen4-35B-A3B UD-Q4_K_XL, Cyrillic draft vocabulary, eight swaps, seven
threads and draft cache boost 3. The machine ran Windows with an RTX 5060 Ti
16 GB (driver 621.01, PCIe 3.0 x8), Xeon E5-1650 v4 and 180 GiB installed RAM.
The engine reported `profile=baseline` with autotuning on. The changes here
use explicit overrides. No engine code or model weights changed.

Both profiles used `--max-context 1048576 --kv q8_0 --lock-experts
--vram-reserve-mib 1280 --conversation-cache-mib 8192 --kv-block-cache 4096
--kv-block-stage-above 128000`. The deployment sets
`STRATA_POLY_MIRROR=1` and `STRATA_POLY_WIN_DIRECT=0`. Leave
`STRATA_GPU_EXPERTS` unset. A fixed cache disables swaps.

The candidate raises the budget from 12,500 to 13,750 MiB and adds the
[environment settings](latency-env.json). The first four flags control
draft graphs and GPU doorbell handling. The next ten let the engine group
prompt work and transfers across batches. The last flag initializes the
staged Q8 host mirror once so a restore can skip clearing it while it is
unused. After KV moves to the host, the regular clearing path resumes.
Larger contexts, vision and concurrent requests were outside this test.

## Pilot runs

The four exploratory runs used the corrected holdout prompts. The first
load took 66.6 s and later loads about 31 s. We kept this first observation
in the [CSV](stage-23.csv) and started fresh pairs after the pilot.

| Label | Budget MiB | Overrides | Tokens/s | New long ms | Cached ms |
|---|---:|---|---:|---:|---:|
| base | 12500 | none | 45.93 | 5176 | 982 |
| high | 13750 | none | 61.76 | 3352 | 1023 |
| read | 13750 | prompt and staged Q8 | 65.16 | 2038 | 129 |
| graph | 13750 | graphs, doorbell and staged Q8 | 69.58 | 3322 | 137 |

These single runs cannot isolate the effect of each switch. The paired
comparison tests the whole profile.

## Reproduction

Use the installed Windows engine with its expert profile, CUDA libraries
on PATH and the Qwen4 config above. The config should contain the complete
control argument list. Start from an empty output directory in a fresh
PowerShell 7 process with no other engine overrides. Set `$scripts` to
the absolute path of this directory, `$config` to the deployment JSON and
`$tools` to the matching terminal/tools directory. Use the Python
environment with the tokenizer dependencies.

```powershell
$original = Get-Content -LiteralPath $config -Raw | ConvertFrom-Json
$flags = Get-Content "$scripts/latency-env.json" -Raw | ConvertFrom-Json -AsHashtable
$env:STRATA_POLY_MIRROR = '1'
$env:STRATA_POLY_WIN_DIRECT = '0'
foreach ($label in 'baseB','fastB','fastC','baseC','fastD','baseD','baseE','fastE') {
    $fast = $label.StartsWith('fast')
    $budget = if ($fast) { 13750 } else { 12500 }
    $suite = if ($label[-1] -in 'B','C') { '--holdout' } else { '--more-ru' }
    $engineArgs = @(& "$scripts/tuned.ps1" -EngineArgs $original.args -BudgetMiB $budget)
    @{args=$engineArgs; tokenizer=$original.tokenizer} | ConvertTo-Json | Out-File "$label.json" -NoClobber -Encoding utf8
    try {
        foreach ($key in $flags.Keys) {
            if ($fast) { Set-Item "Env:$key" $flags[$key] }
        }
        python -B "$scripts/measure.py" $label $original.exe "$label.json" --tools $tools $suite --rounds 2 --length 192 --sample-gpu 0
        if ($LASTEXITCODE) { throw "Measurement failed for $label" }
        python -B "$scripts/checks.py" "$label.json" --tools $tools $label
        if ($LASTEXITCODE) { throw "Probe mismatch for $label" }
    } finally {
        foreach ($key in $flags.Keys) { Remove-Item "Env:$key" -ErrorAction SilentlyContinue }
    }
}
python -B "$scripts/report.py" baseB fastB fastC baseC
python -B "$scripts/report.py" baseD fastD baseE fastE
```

The [runner](measure.py) now sends real line breaks in the warehouse prompt.
Older holdout CSVs used literal backslash-n pairs. Keep the local JSON, JSONL
and logs private. They include paths, environment values and token IDs.
The CSV repeats the process load time, initial number of resident experts
and minimum free VRAM sampled every 250 ms on each request row.

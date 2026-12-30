# Stage 25 | Qwen4 expert placement, draft windows and replay

**Fast profile recommendation for this host** — add
`STRATA_SPEC_FIXED=1` to the [stage 24 environment](latency-env.json).
Keep the adaptive policy in the normal profile. The change is an
existing runtime option and requires no new serving binary.
Across three pairs with dynamic expert placement, throughput rose
from 57.22 to 63.19 tokens/s (+10.4%). Individual gains ranged from
2.3% to 14.8%. The tests cannot isolate the contribution of draft
costs from changes in initial expert placement and system load.

The starting point is the [stage 24 fast profile](STAGE-24.md) on an RTX
5060 Ti 16 GB and a Xeon E5-1650 v4. It uses a 1M context, Q8 KV,
a Cyrillic draft vocabulary, eight swaps and a 13,750 MiB budget.
All serving tests use the installed stage 24 engine. The new CLI build
is for controlled replay. [Request data](stage-25.csv) includes warmups.
The serving rates below pool generated tokens over engine decode time.
Elapsed time includes prompt processing and excludes startup, warmup
and the final probes. Minimum free VRAM comes from 250 ms samples.

## Draft policy in live generation

`STRATA_SPEC_FIXED=1` uses the built-in cost estimates for the
speculative windows in every context bucket. The model still picks its
own tokens, and the number of drafts varies. All configurations keep
the maximum window at eight. The comparison uses two rounds per
process with a 64-token warmup. Each round covers six tasks with a
192-token limit. The first task moves to the end in round two.
E uses the holdout prompts, F the extended Russian suite.

| Process order | Initial experts | Tokens/s | Russian | Python | JSON | Short median TTFT (ms) | Elapsed (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| staticE | 5202 | 57.75 | 55.94 | 59.98 | 59.07 | 344 | 45.71 |
| refE | 5108 | 50.31 | 47.77 | 54.36 | 50.86 | 374 | 52.28 |
| refF | 5202 | 56.09 | 54.47 | 56.36 | 60.91 | 357 | 47.93 |
| staticF | 5234 | 63.42 | 60.59 | 65.80 | 68.03 | 318 | 41.85 |

Across 24 measured requests per mode the adaptive reference delivered
53.04 tokens/s and fixed costs delivered 60.45 (+14.0%). Elapsed time
fell from 100.21 to 87.55 seconds. Expert hits rose from 85.13% to
85.48% and draft acceptance from 69.39% to 69.91%. The fixed runs had
32–94 more experts at startup. The MTP threshold also differed by
0.01 on F. Background load varied, and both reference runs were
slower than the earlier stage 24 measurements.

H repeated F in reverse order after the frozen-cache and dialogue
tests. Both H processes were faster than the earlier pair.

| Process order | Initial experts | Tokens/s | Russian | Python | JSON | Short median TTFT (ms) | Elapsed (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| staticH | 5234 | 69.50 | 66.40 | 76.01 | 67.41 | 318 | 38.74 |
| refH | 5202 | 67.93 | 65.96 | 70.28 | 69.52 | 316 | 40.01 |

H gained 2.31% overall and lost 3.0% on JSON. The initial expert
counts and threshold differences matched F. Across E, F and H, 26 of
36 paired requests decoded faster with fixed costs. Elapsed time for
the 36 requests per mode fell from 140.23 to 126.29 seconds. Short
median TTFT fell from 337 to 321 ms. Russian rose from 55.10 to 60.68
tokens/s, Python from 59.56 to 66.63 and JSON from 59.45 to 64.57.
The minimum sampled free memory across the three fixed runs was 969 MiB.
All four known-answer probes passed in each process. Only two of the
36 full completions matched token for token, so the runs measure live
workloads with different answers. The probes give limited quality coverage.

For pair G, both processes began with 5,000 resident experts and the
same MTP threshold of 0.45. This override freezes expert placement
throughout the run, disabling swaps. With the same prompts as E, the
hit rate fell to 53.44% (adaptive) and 53.98% (fixed). Throughput was
43.79 vs 43.92 tokens/s (+0.3%) and elapsed time was 60.97 vs 60.99 s.
Russian fell from 37.44 to 36.44 tokens/s. The large gain in E did
not carry over to a frozen cache. Keep dynamic placement for serving.

Two later runs enabled CPU activation reuse with the adaptive policy.
They measured 62.06 tokens/s on F and 59.69 on E, or 60.85 pooled
(57.80 Russian, 63.70 Python, 65.36 JSON, 86.81 seconds elapsed).
Both started after the two reference processes and a separate replay
experiment. The different time of measurement and the reversal
on replay make this insufficient evidence to enable CPU reuse.

## CPU down projection on recorded work

[Replay timings](stage-25-replay.csv) cover a Python request captured
from refC, round zero. The CLI feeds 41 prompt and 192 answer tokens
through the model with `--follow`. It resets the draft policy before
each request, uses fixed draft costs, keeps the same 4,800 resident
experts and sets the CPU share for prompt processing to zero. It
keeps the large-context KV block cache enabled. Each process runs
nine requests and discards the first from timing. Rates count 191
decode transitions per answer. Forced tokens skip normal token
selection, so these rates describe replay only.

`replay.py` verifies each emitted token ID. It compares the recorded
input and answer, seed profile, cumulative draft counts at each step
and aggregate expert hits and lookups across warmed runs. A matching
schedule checks the amount of speculative work. It cannot establish
that every expert ID or logit matched. The [stage 12 CPU change](STAGE-12.md)
reuses activation pointers for compatible down projections.

| Run | Reuse | Tokens/s | Decode time CV | CPU expert ms/token | Verify (s) | Draft (s) |
|---|---|---:|---:|---:|---:|---:|
| fixedB | off | 73.62 | 2.67% | 5.436 | 21.57 | 2.09 |
| reuseB | on | 76.67 | 1.90% | 4.999 | 20.32 | 2.02 |
| reuseC | on | 60.43 | 13.82% | 5.595 | 26.04 | 2.68 |
| fixedC | off | 73.81 | 4.47% | 5.051 | 20.98 | 2.05 |

The last two columns give raw CUDA event spans over all nine requests.
They include waits and can overlap CPU work. All 36 requests had the
same schedule, 82 accepted drafts out of 129, 67,204 hits out of 77,880
expert lookups and zero swaps. Reuse gained 4.1% in pair B and lost
18.1% in pair C. Pooled rates were 73.71 off and 67.59 on. During
reuseC, individual warmed requests took 2.70–4.05 seconds. The cause
of that variation remains unresolved. Keep reuse off by default.

## Expert profiles

The training process started from a copy of the bundled profile. It ran
two rounds of the extended Russian suite at 256 tokens, including the
standard warmup and final probes. The delta contained 2,601,728 counts.
The blend gave that delta and the stock profile equal weight. Each
process read its own fresh copy because the engine updates explicit
profiles. The test used different prompts from training, in process
order baseA, mixA, mixB, baseB. Each ran two rounds of six tasks at
192 tokens, with a 64-token warmup.

| Profile | Tokens/s | Russian | Python | JSON | Expert hits | Short median TTFT (ms) | Elapsed (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Stock | 53.20 | 61.99 | 65.02 | 29.73 | 84.98% | 365 | 98.87 |
| Blend | 59.89 | 61.14 | 62.99 | 51.64 | 85.11% | 394 | 89.96 |

One stock JSON response ran at 12.29 tokens/s. GPU utilization dropped
to zero for several seconds. The cause is unknown. As a sensitivity
check, dropping the second JSON task from **all four** processes gives
62.49 vs 60.38 tokens/s in favor of stock. The blend also started with
32–64 more experts resident. Keep the bundled profile.

## Window and thread screen

These three fresh processes ran later, with changing background load.
The second round rotates the first task to the end. Each configuration
has one run, so small differences could easily be noise. The CPU row
changes both pools together. The PLE pool gathers token embeddings.

| Run | MTP window | CPU / PLE threads | Tokens/s | Russian | Python | JSON | Short median TTFT (ms) | Elapsed (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| refC | 8 | 7 / 32 | 55.94 | 56.84 | 59.89 | 47.42 | 368 | 47.36 |
| win4C | 4 | 7 / 32 | 57.66 | 61.48 | 51.94 | 59.72 | 368 | 45.98 |
| cpuC | 8 | 6 / 6 | 49.07 | 46.58 | 47.30 | 64.15 | 426 | 54.12 |

The legacy four-token window improved JSON in this run but cost 13.3%
on Python. Keep the current defaults for mixed workloads.

## Long dialogue with reasoning

The dialogue starts with 10,780 tokens, a synthetic event log containing
one error. The second turn asks for the same record as JSON. A fresh
copy of the first question starts round two. All processes used high
reasoning effort, temperature 1, top-p 0.95, top-k 20, seed 42 and a
768-token ceiling. The second message includes the first reply verbatim.

| Run | Warmup time (ms) | First log TTFT (ms) | First follow-up TTFT (ms) | Repeated log TTFT (ms) | Strict answers |
|---|---:|---:|---:|---:|---:|
| coldD | 0 | 5865 | 484 | 226 | 3/4 |
| warmD | 735 | 4072 | 434 | 181 | 4/4 |
| staticD | 0 | 6156 | 500 | 166 | 4/4 |

All reused 10,779 input tokens on the repeated log. All six follow-ups
reused the previous prompt and all but one generated token. The failing
reply used Markdown fences around an otherwise correct JSON object.
The one-token warmup ran after model load. Counting load and warmup,
time from launch to first user token was 39.70 vs 42.79 seconds.
Compilation overlapped the initial screen and output lengths differed,
so these numbers do not establish a startup gain. A later cold test
with fixed costs (staticD) passed both rounds but was 291 ms slower
to the first token than coldD. Minimum sampled free VRAM in staticD
was 937 MiB. The dialogue only exercises a small part of the context.

## Reproduction

Use the same library search path, mirror settings and
[latency flags](latency-env.json) as stage 24. The examples assume
PowerShell, a scratch working directory, an absolute path to the tools
directory in `$scripts` and the tokenizer tools directory in `$tools`.
`$fast` is the fast configuration and `$exe` is the installed binary.
Use fresh labels and profile copies in each process.

~~~powershell
Copy-Item stock.prof train.prof
python -B "$scripts/measure.py" train $exe $fast --tools $tools --rounds 2 --length 256 --more-ru --extra --expert-profile "$PWD/train.prof"
python -B "$tools/blend_poly_profile.py" delta train.prof stock.prof --out work.prof
python -B "$tools/blend_poly_profile.py" blend stock.prof:1 work.prof:1 --out blend.prof
foreach ($label in 'baseA','mixA','mixB','baseB') {
    $seed = if ($label.StartsWith('base')) { 'stock.prof' } else { 'blend.prof' }
    Copy-Item $seed "$label.prof"
    python -B "$scripts/measure.py" $label $exe $fast --tools $tools --holdout --rounds 2 --sample-gpu 0 --extra --expert-profile "$PWD/$label.prof"
    if ($LASTEXITCODE) { throw "Run failed for $label" }
    python -B "$scripts/checks.py" $fast --tools $tools $label
    if ($LASTEXITCODE) { throw "Probe mismatch for $label" }
}
~~~

For the window screen, use the same arguments as refC with
`--extra --mtp-window 4` at the end. For cpuC, set
`$env:STRATA_PLE_THREADS='6'` and add `--cpu-threads 6` to refC.
Clear the override before running the following experiments. Run
`checks.py` as above for each label, including the dialogue runs.

~~~powershell
$options = @('--tools',$tools,'--rotate','--record-inputs','--rounds',2,'--length',192,'--sample-gpu',0)
python -B "$scripts/measure.py" refC $exe $fast @options --holdout
foreach ($warm in 0,1) {
    python -B "$scripts/measure.py" "dialogue$warm" $exe $fast --tools $tools --dialogue --temperature 1 --rounds 2 --length 768 --warmup $warm --sample-gpu 0
}
~~~

For live generation, use the refC command with a new label and
`--holdout` for E and G or `--more-ru` for F and H. Set
`$env:STRATA_SPEC_FIXED='1'` only for the static runs and
`$env:STRATA_POLY_DOWN_REUSE='1'` only for the reuse runs.
For both G runs also set `$env:STRATA_GPU_EXPERTS='5000'`.
For staticD, repeat dialogue0 with fixed draft costs enabled.
Run each process with a clean stage 24 environment before applying
its individual overrides.

To replay, build `strata-poly` from this revision and set `$newExe`
to the resulting executable. Use the same recording for every run.
The exact generated tokens can vary across captures. Start with the
stage 24 environment, including its DLL search path, in a fresh shell.

~~~powershell
$env:STRATA_GPU_EXPERTS = '4800'
try {
    foreach ($label in 'fixedB','reuseB','reuseC','fixedC') {
        $env:STRATA_POLY_DOWN_REUSE = if ($label.StartsWith('reuse')) { '1' } else { '0' }
        $compare = @()
        if ($label -ne 'fixedB') { $compare = @('--compare','fixedB.json') }
        python -B "$scripts/replay.py" $label $newExe $fast refC.jsonl --profile stock.prof --repeat 9 --phases @compare
        if ($LASTEXITCODE) { throw "Replay failed for $label" }
    }
} finally {
    Remove-Item Env:STRATA_GPU_EXPERTS,Env:STRATA_POLY_DOWN_REUSE -ErrorAction SilentlyContinue
}
~~~

Keep local recordings, configs and logs private. They can contain
paths, token IDs and environment values. The input recording option
saves complete prompts, including previous replies in dialogue mode.

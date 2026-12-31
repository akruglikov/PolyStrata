# Stage 26 | Qwen4 expert transfers on the RTX 5060 Ti

**Keep the regular mirror and eight swaps.** Holding all 10,496
experts in pinned RAM removed 49.27 GiB of scheduled return traffic
across three pairs of launches. Generation slowed down overall.
The full mirror remains opt-in and the installed profile is unchanged.

## What changed

The regular CUDA mirror gives a pinned buffer back to a spare list when
its expert moves to the GPU during a pair replacement. Safe reuse can
require waiting for three streams. If a later eviction has no host copy,
the engine also copies the weights back to the CPU.

With `STRATA_POLY_FULL_MIRROR=1` and `--lock-experts`, the engine can
keep a pinned copy for each tradeable expert, including the ones already
in VRAM. The swap worker can reuse that source on later uploads.
The event protecting the outgoing VRAM slot stays in place. This option
uses the regular CUDA mirror path with its existing eligibility checks.
If the larger plan would violate RAM headroom, the ordinary plan still
applies. Allocation failures follow the existing mirror fallback.
Look for `full mirror:` at startup to confirm activation.

`STRATA_POLY_SWAP_AUDIT=1` prints counters at shutdown if pairs ran.
The byte count covers planned device-to-host transfers for outgoing
experts at pair dispatch. The return count covers calls to recycle a
mirror buffer in the swap completion loop. Both include warmup and
probes. Uploads, other PCIe traffic and actual bus utilization are
outside the scope of these counters.

## Serving test

Both modes use the same Release CUDA executable, RTX 5060 Ti 16 GB,
Xeon E5-1650 v4 and [stage 25 fast settings](STAGE-25.md). These include
seven CPU threads, a 13,750 MiB budget, Q8 KV, a 1,048,576-token limit
and fixed draft costs. The test prompts exercise only part of that limit.
Each launch starts with its own copy of the same expert profile.
Placement and generated text can vary. Each process warms up for 64
tokens, runs six prompts twice with a one-position rotation, then
answers four short probes. A uses the holdout set and B uses more-ru.
C repeats the entire A set with the eight-swap launch order reversed.

See the [request measurements](stage-26.csv) and [swap counters](stage-26-swaps.csv).
Pool generated tokens over decode seconds, excluding warmup and probes.
Short time to first token is the median for inputs under 500 tokens.
Free VRAM is the minimum of 250 ms samples. Load time runs from launch
until READY and includes mirror construction.

### Results at eight swaps

| Mirror | Pinned GiB | Swap pairs | Return GiB | Buffer returns | Tokens/s | Russian | Python | JSON | Short TTFT ms | Elapsed s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Regular | 11.8 | 26,915 | 49.27 | 26,891 | 50.28 | 52.81 | 43.60 | 60.06 | 353.7 | 156.32 |
| Full | 20.6 | 26,568 | 0 | 0 | 46.12 | 49.24 | 38.53 | 57.89 | 369.1 | 169.59 |

The full mirror won 13 of 36 matches with a median paired change of
−1.11%. Expert hit rates were 84.59% and 84.91%. Median launch time
rose from 33.60 to 37.48 seconds. Minimum free VRAM was 955 and
956 MiB respectively. All 32 known-answer probes across eight
launches passed. Two of 36 full completions in the eight-swap pairs
matched token for token. These probes provide limited quality coverage.

### Sensitivity to slow requests

At eight swaps, A moved from 45.90 to 57.53 tokens/s and B moved
from 59.76 to 63.41. The first measured Python response in refA
took 16.516 s for 192 tokens (11.63 tokens/s). Its cause is unknown.
Across both sets, the raw rate rose from 51.92 to 60.32 tokens/s,
but the new mode won just 10 of 24 pairs. The median paired change
was −0.54%. Removing that one matched input on both sides gives
61.14 vs 60.40 tokens/s (−1.2%). All rows remain in the CSV.
The B pair started with 5,171 GPU experts in each process. A started
with 5,139 in fullA and 5,171 in refA.

Repeating A in reverse order (C) yielded 47.29 vs 31.35 tokens/s.
Both modes had slow responses. As a post-hoc sensitivity check over
A, B and C, exclude a pair if either rate fell below 30 tokens/s.
This removes round-zero code in A and round-zero code, ru and
ru_story in C. The remaining 32 pairs give 60.90 vs 58.34 tokens/s.

### Changing the swap limit

This comparison uses only full mirrors and the original A and B
prompts. The 16-swap screen ran B then A in separate launches.

| Limit | Pairs dispatched | Expert hits | Tokens/s | Russian | Python | JSON | Short TTFT ms | Elapsed s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 17,587 | 84.95% | 60.32 | 58.16 | 63.34 | 61.33 | 359.3 | 88.99 |
| 16 | 24,555 | 85.68% | 49.37 | 43.89 | 52.95 | 64.91 | 376.1 | 107.07 |

Increasing the limit helped JSON on both sets but won only 11 of 24
comparisons overall (median −1.56%). Two first-round responses in
full16B ran at 26.40 and 10.49 tokens/s. Omitting the same two pairs
from both modes gives 60.83 vs 62.33 tokens/s over 22 requests.
That reversal and the different initial cache sizes make the raw loss
an unreliable estimate of the cost of a larger swap limit.

### Controlled replay

A separate control used the stage 25 refC Python recording (41 prompt
tokens, 192 output tokens), 4,800 resident experts, phase profiling and
four repeats per mode. The three warm repeats had identical draft
schedules, 82 of 129 drafts accepted and 67,204 of 77,880 expert
lookups served from VRAM. The regular mirror reached 70.97 tokens/s
(CV 0.92%) and the full mirror 70.94 (CV 1.54%). This test forces
the recorded tokens and freezes expert placement. It isolates the
steady path with zero swaps. It cannot measure savings from replacing
experts or validate free generation.

With active swaps we also compared the most probable token on the
same recorded prefix at each position. Two regular launches began
with 5,171 and 5,234 resident experts and agreed on 182 of 192 steps.
The full launch began with 5,045 and agreed with those runs on 184
and 183 steps respectively. This is consistent with variation across
launches. It does not establish numerical equivalence.

## Reproduction

Use the [stage 25](STAGE-25.md) PowerShell setup, including the DLL
search path, [latency flags](latency-env.json) and seed profile.
Set `$exe` to this revision's CUDA build. Set `$fast16` to a copy of
the fast config with only `--expert-swaps` changed from 8 to 16.
Use separate working directories or fresh labels for reruns.

~~~powershell
$env:STRATA_SPEC_FIXED = '1'
$env:STRATA_POLY_MIRROR = '1'
$env:STRATA_POLY_WIN_DIRECT = '0'
$env:STRATA_POLY_SWAP_AUDIT = '1'
foreach ($label in 'fullA','refA','refB','fullB','full16B','full16A','refC','fullC') {
    $env:STRATA_POLY_FULL_MIRROR = if ($label.StartsWith('full')) { '1' } else { '0' }
    $suite = if ($label.EndsWith('B')) { '--more-ru' } else { '--holdout' }
    $config = if ($label.Contains('16')) { $fast16 } else { $fast }
    Copy-Item stock.prof "$label.prof"
    python -B "$scripts/measure.py" $label $exe $config --tools $tools $suite --rotate --record-inputs --rounds 2 --length 192 --sample-gpu 0 --extra --expert-profile "$PWD/$label.prof"
    if ($LASTEXITCODE) { throw "Measurement failed for $label" }
    python -B "$scripts/checks.py" $fast --tools $tools $label
    if ($LASTEXITCODE) { throw "Probe failed for $label" }
}
~~~

For the control, use the earlier stage 25 recording in a separate
directory. The live refC above is a new measurement.

~~~powershell
$env:STRATA_GPU_EXPERTS = '4800'
$env:STRATA_POLY_FULL_MIRROR = '0'
python -B "$scripts/replay.py" refReplay $exe $fast $recording --profile stock.prof --repeat 4 --phases
$env:STRATA_POLY_FULL_MIRROR = '1'
python -B "$scripts/replay.py" fullReplay $exe $fast $recording --profile stock.prof --repeat 4 --phases --compare refReplay.json
Remove-Item Env:STRATA_GPU_EXPERTS
~~~

For the active score check, use the same input and output ID lists
with `--tokens` and `--follow` in separate CLI processes with fresh
profile copies. Set `--top-probs 5 --max-new 192 --temperature 0 --seed 42`,
omit `--repeat-follow` and leave `STRATA_GPU_EXPERTS` unset. Compare the
first ID of each stderr `top` line in regular, full and regular runs.

Keep local recordings private. They contain token IDs, paths and
environment settings.

# Stage 32 | Measuring Qwen4 expert waits on the GPU

The [stage 28](STAGE-28.md) traces showed that CPU and step times
often move together. A separate CUDA build now measures how long
the consumer waits for a host acknowledgement. These counters are
disabled by default. The installed engine is unchanged.

## Measurement boundaries

Define `STRATA_POLY_BELL_TIMING=1` for both C++ and CUDA compilation
in a separate SM 120 build. Use one GPU, ordinary non-deferred
expert requests and `--follow`. Keep the control build free of
that define. [Host counters](../../engine/src/poly/bell_timing.hpp)
and device totals reset immediately before decode. Read them after
each response, outside the timed interval. The diagnostic writes one
`bell timing` line per answer to stderr. The [CSV](stage-32.csv)
retains the cold run (rep 0) and four measured repeats per launch.

- `host_ns` starts when the host enters the expert job and ends on
  return before acknowledgement. It excludes initial dispatch delay.
  `ready_ns` ends at the last observed zero outstanding worker count.
  Both are summed across host jobs.
- `tail_ns` counts time from the caller finishing queue work to
  observing completion, over all worker batches. It includes timer
  overhead and scheduling delays. It cannot identify which worker
  was last or measure the spread between all workers.
- `wait_ns` sums the device global timer around `bell_wait` in the
  single-block addition kernel. `max_ns` records the longest single
  wait in each answer. The interval includes polling and visibility
  delays. Other work can run concurrently on the GPU.
- The host and GPU durations overlap. Never add the two or subtract
  timestamps from different clocks. The fractions below measure
  consumer waiting, not a guaranteed speedup or whole-device idle time.

## Replay

Use the stage 28 Python and JSON recordings with the same frozen
4,800 experts, seven threads, fixed costs, Q8 KV, context limit
1,048,576 and `STRATA_POLY_MTP_WINDOW=3`, `STRATA_POLY_MTP_CUM=1`.
These replay builds logged a threshold of 0.46. The installed
free-generation tests logged 0.45. Run the following once per build
and task, with a separate label for each process.

~~~powershell
python -B "$scripts/replay.py" $label $exe $fast $recording --profile stock.prof --repeat 5 --case $case --steps --compare "$reference/$($case)3.json"
~~~

Check the output IDs, frozen cache fingerprint, warm draft schedule
and VRAM counts. Each answer decodes 191 tokens after prefill.
Use totals over the four warm repeats for each rate, per-token cost
and wait fraction. Each ordinary host job matched one device wait
in the aggregate. Some CPU expert uses bypass this measured path.

## Results

| Recording | Control tok/s | Timed tok/s | Host ms/token | Ready ms/token | Tail ms/token | GPU wait ms/token | Wait / decode |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 67.97 | 72.80 | 6.090 | 6.073 | 0.707 | 4.561 | 33.2% |
| JSON | 28.24 | 32.75 | 23.549 | 23.512 | 2.377 | 22.207 | 72.7% |

The observed path accounted for 11,378 of 11,402 CPU expert uses
on Python and 54,907 of 55,041 on JSON per warm answer. The longest
individual GPU waits were 3.34 and 18.09 ms respectively. Python
used 3,328 jobs per answer and JSON 3,112. The JSON jobs handled
many more expert uses, with 38.7% VRAM hits versus 84.9% on Python.
A fixed cache can exaggerate this difference relative to normal
dynamic placement.

Launch order was timed then control for Python and control then
timed for JSON. The controls had 4.9% and 15.6% variation in warm
decode times. Other compiler processes were active around the JSON
comparison. The timed builds ran faster in both cases, but these
measurements do not resolve the cost of instrumentation. Repeat
JSON in reverse order before interpreting changes in throughput.

The worker completion tail alone took about 5.1% and 7.8% of
decode time. Test thread count and work distribution on the
same recording first. Verify any improvement on unforced answers
with the dynamic expert cache before changing a launch profile.

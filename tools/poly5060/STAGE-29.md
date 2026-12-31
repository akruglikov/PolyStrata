# Stage 29 | Qwen4 CPU worker waiting on Windows

## Motivation

At [stage 28](STAGE-28.md), CPU expert time and execution time
often moved together on repeated steps with the same width.
Both include overlapping work, so this observation cannot isolate
the time a faster CPU path could save.

On Windows the [expert worker and auxiliary loops](../../engine/src/poly/cpu_experts.cpp)
can spin for 2,500 microseconds before sleeping. A shorter budget
may free CPU time for other threads, but a wakeup can cost time too.
Zero selects an older waiting strategy. This experiment varies the
positive time budget while keeping the same waiting algorithm.

## Protocol

Use the same recorded Python answer, build, 4,800 fixed GPU experts,
seven CPU threads, context limit, fixed costs and window of eight
as in stage 28. Repeat six times per process with step tracing.
Drop the cold timing (repeat 0) only from the comparisons. The
[run data](stage-29.csv) includes it. Verify identical output IDs,
stable warm draft schedules, expert counts and cache fingerprint.
Each step trace must also recover the engine totals for accepted
and offered drafts and for VRAM hits and expert lookups.

Pool decoded tokens over the engine's decode time. For each repeat,
compute the 95th percentile of step execution times by linear
interpolation at 0.95 times the number of gaps between observations.
Report the median of these percentiles. CPU time includes coordination
and can overlap GPU work.

## Results

| Launch | Spin µs | Tok/s | Median tok/s | Decode CV | Median step p95 ms | CPU ms/token |
|---|---:|---:|---:|---:|---:|---:|
| refA | 2500 | 68.27 | 67.25 | 5.46% | 53.31 | 6.558 |
| shortA | 500 | 72.81 | 73.52 | 2.35% | 41.87 | 6.088 |
| shortB | 500 | 66.59 | 66.26 | 2.69% | 48.73 | 7.077 |
| refB | 2500 | 71.15 | 72.03 | 3.06% | 50.04 | 6.100 |
| Default, pooled | 2500 | 69.68 | 70.83 | 4.75% | 50.21 | 6.329 |
| Short, pooled | 500 | 69.56 | 69.98 | 5.28% | 44.77 | 6.582 |

All four processes used the same expert set and produced the same
warm counts of 108 steps, 83 accepted drafts out of 134 and 66,823
hits in 79,152 lookups per answer. Shorter spinning improved throughput
by 6.65% in A and reduced it by 6.41% in B. The lower median p95 at
500 µs did not translate into a throughput gain. Keep the default
on this host. These results cover one recorded answer.

## Reproduction

Use the [stage 28 replay setup](STAGE-28.md#reproduction) in a fresh
directory. Set the fixed policy, mirror, direct access and expert
count as for replay there. Leave the cumulative rule on automatic.

~~~powershell
$env:STRATA_POLY_MTP_WINDOW = '8'
foreach ($label in 'refA','shortA','shortB','refB') {
    $env:STRATA_POLY_CPU_SPIN_US = if ($label.StartsWith('ref')) { '2500' } else { '500' }
    $control = @()
    if ($label -ne 'refA') { $control = @('--compare','refA.json') }
    python -B "$scripts/replay.py" $label $exe $fast $recording --profile stock.prof --repeat 6 --case code --steps @control
    if ($LASTEXITCODE) { throw "Replay failed for $label" }
}
~~~

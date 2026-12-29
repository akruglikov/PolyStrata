# Stage 9 | CPU down projection on RTX 5060 Ti

**Try 32 output rows per CPU task in the model test.** It gave the lowest
median time in four of six fixture cases. Keep 16 as the default. A CPU
fixture cannot establish a gain in generation speed.

[108 CPU timings](stage-9-cpu.csv) · [Fixture](cpu_down_bench.cpp) · [CPU profile](STAGE-7.md)

## Change

`STRATA_POLY_DOWN_ROWS=32` or `64` changes the CPU down projection task
size for 2,048 embedding and 512 intermediate dimensions with Q5_K or Q6_K
down weights. The default and unrecognized values use 16. T-MAC retains
its own tile size. At this width, the three sizes create 128, 64 or 32
tasks per down projection. Larger tasks reduce work queue operations and
can increase load imbalance. The experiment leaves accumulation order and
the gate and up products unchanged.

## CPU fixture

Six workers on the [stage 1 machine](RESULTS.md#test-conditions) ran
the full CPU expert path with synthetic weights and inputs. The two
combinations match the model's 24 Q4_K / Q6_K and 17 Q5_K / Q5_K layers.
Each input row uses two experts, one shared across rows. The fixture
rotates through 64 sets of weights. For each shape, 64 untimed calls
feed a checksum over every output float, followed by 512 timed calls.

All six checksums matched the pre-change build for each of the 18
candidate launches and a separate invalid-setting control. This checks
the fixed fixture inputs on this host. No weights or generated answers
are in the data.

Median microseconds per call across six launches, lower is better.
Percentages compare the median with 16 rows per task.

| Gate and up / down | Input rows | 16 | 32 | 64 | 32 vs 16 | 64 vs 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q4_K / Q6_K | 1 | 203.63 | 200.79 | 202.75 | -1.40% | -0.43% |
| Q4_K / Q6_K | 3 | 461.46 | 438.45 | 443.11 | -4.99% | -3.98% |
| Q4_K / Q6_K | 6 | 854.17 | 806.28 | 809.22 | -5.61% | -5.26% |
| Q5_K / Q5_K | 1 | 185.28 | 185.51 | 186.13 | +0.13% | +0.46% |
| Q5_K / Q5_K | 3 | 419.00 | 421.61 | 433.72 | +0.62% | +3.51% |
| Q5_K / Q5_K | 6 | 779.59 | 758.55 | 771.37 | -2.70% | -1.05% |

## Reproduction

Build a separate Release executable with the same flags, objects and
libraries as `strata-poly`, replacing `main.cpp` with `cpu_down_bench.cpp`.
Use the normal CLI for model measurements. Set `$bench` to the fixture path
and run in a fresh directory. Compare each checksum with the corresponding
case linked against the unchanged [engine](https://github.com/akruglikov/PolyStrata/commit/5184e2787bd01ad069e5ac3f537984e00f5cbf36).
CSV `block` indexes the six permutations, `launch` the order in each.

```powershell
$block = 0
foreach ($order in "16 32 64","32 64 16","64 16 32","64 32 16","32 16 64","16 64 32") {
    $block++
    foreach ($size in $order.Split(" ")) {
        $env:STRATA_POLY_DOWN_ROWS = $size
        & $bench | Set-Content -Encoding ascii "cpu-$block-$size.csv"
        if ($LASTEXITCODE) { throw "CPU fixture failed" }
    }
}
```

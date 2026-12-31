# Stage 31 | Qwen4 step latency and independent Python checks

Keep window 8 for now. The [earlier speed gain](STAGE-30.md)
survived on the full untraced sample. A new Python test exposed
a wrong answer at window 3 and uneven results on code.

## Step timings

Use the [stage 30 setup](STAGE-30.md) with `--steps`, explicit
`STRATA_POLY_MTP_CUM=1` and windows 3 then 8 on holdout (I),
8 then 3 on more Russian (J). The installed binary, initial
expert profile, seven threads, Q8 KV and 1,048,576 context limit
were unchanged. Each process had a warmup, two rotated rounds
of six 192-token requests and four short checks. All 16 passed.
The [request data](stage-31.csv) includes 4,922 measured steps
across 48 responses, excluding warmup and probes.

| Group | 8 tok/s | 3 tok/s | Pooled p95 step ms at 8 / 3 |
|---|---:|---:|---:|
| All | 62.82 | 64.31 | 55.04 / 50.37 |
| Russian | 64.64 | 68.54 | 36.23 / 34.96 |
| JSON | 55.92 | 63.19 | 81.22 / 79.80 |
| Short Python | 67.53 | 57.76 | 46.21 / 46.45 |
| Long Python | 60.96 | 61.00 | 48.92 / 48.73 |

Pool the individual solo execution times within each group and
linearly interpolate at 0.95 of the zero-based index range.
The median of per-response p95 values was 38.25 / 38.42 ms.
The traces covered all 191 tokens after prefill in each request.
Summed step widths minus one per step matched offered drafts.
The gap between accepted drafts and extra tokens actually returned
was zero or one at the generation limit. Median time to token 32
rose from 890 to 920 ms and from 797 to 829 ms on long repeats.

The first process (I, window 3) loaded 5,045 GPU experts versus
5,171 in the other three. Its first Python answer included three
steps over 500 ms. Two steps in a Russian answer at window 8 also
exceeded 500 ms. The CPU expert counters on these steps were
only 10–16 ms. The cause of the stalls remains open. Keep all
steps and report traced trials separately from production rates.

## New prompts without tracing

Use the same command with `--python-suite` in place of the old
suite flag, omit `--steps`, run window 8 then 3 (K). Keep the
cumulative rule on. [Eight request pairs](stage-31-python.csv)
shared input IDs, with 5,139 / 5,171 experts in VRAM. Only one
output pair matched exactly. Rates divide summed output tokens by
summed decode seconds, excluding loading, warmup and prefill.

| Untraced sample | Pairs | 8 tok/s | 3 tok/s | Median ms to token 32 at 8 / 3 |
|---|---:|---:|---:|---:|
| New Python prompts K | 8 | 79.55 | 76.44 | 722 / 709 |
| Short Python E–H and K | 16 | 76.57 | 78.21 | 778 / 733 |
| All E–H and K | 56 | 72.12 | 75.97 | 803 / 782 |

Window 3 won three of eight K pairs with a median change of
−2.37%. All pairs exceeded 30 tok/s. E–H combines the builds
and prompt suites documented in stages 28 and 30.

Run [checks.py](checks.py) after measuring. It intentionally exits
with failure for both K runs. Exact matches were 8/11 and 9/11.
Both added Markdown or explanations to some answers. At window 8
all three failures had the right value. At window 3 the model
answered 12 for the sum of odd numbers below 7 (expected 9).
Both passed the Russian and strict JSON checks. With different
generated sequences a single error cannot establish causality.
Repeat in reverse order and include an intermediate window before
considering a change to the fast preset.

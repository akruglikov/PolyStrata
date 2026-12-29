# Time to the first token and to a complete answer

On [stage 14](STAGE-14.md) stock PolyStrata, the Cyrillic draft list
saved a mean 250 ms per 192-token answer, including 350 ms on Russian
prompts. Most of the gain came after the first token. On the first
long prompt the first token arrived 14 ms later, on average.

## Reading the tables

Time columns show mean paired differences in milliseconds. Negative
values mean less waiting. Decode change compares pooled token rates.
Wins count individual requests with shorter total time. Repetitions
within each process share cache state. They are not independent trials.

The first token and the complete 192-token response were measured from
the request write through receipt of that token or the DONE line.
The 32 and 64 columns below are **estimates**. They linearly interpolate
between those two timestamps. Speculative decoding can deliver tokens
in batches, and shortening a request may affect its execution. These
columns cannot establish short-answer performance on their own.
When both token timestamps are recorded, [latency.py](latency.py)
uses them directly and omits the estimate label.

## Cyrillic vs standard vocabulary, same stock build

[Request timings](stage-14.csv) cover six balanced blocks with the
same swap count, boost, and memory budget. Each row is paired by
block, task and repetition.

| Task | Pairs | Decode change | First (ms) | 32 est. (ms) | 64 est. (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 108 | +7.79% | -6.3 | -45.9 | -86.7 | -250.3 | 92 |
| Russian | 54 | +11.87% | -4.4 | -60.5 | -118.4 | -350.0 | 52 |
| Python | 18 | +2.27% | -25.6 | -36.6 | -48.0 | -93.6 | 12 |
| JSON | 18 | +6.21% | -1.5 | -43.5 | -86.7 | -259.8 | 15 |
| Long first | 6 | +5.47% | +14.4 | -10.8 | -36.9 | -141.2 | 5 |
| Long cached | 12 | +2.53% | -3.0 | -15.0 | -27.4 | -76.9 | 8 |

## Four vs zero expert swaps, same fork build

[Stage 16](STAGE-16.md) held draft boost at three for this subset of
the [request timings](stage-16.csv). The baseline here is zero swaps.
The swap setting helped all 36 Russian requests and all 12 JSON
requests. For Python, four swaps added an average 127 ms and won
five of twelve comparisons. This single prompt gives limited evidence
for the effect on programming workloads generally.

| Task | Pairs | Decode change | First (ms) | 32 est. (ms) | 64 est. (ms) | 192 (ms) | Wins at 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 72 | +42.28% | -1.4 | -214.0 | -433.4 | -1311.2 | 63 |
| Russian | 36 | +74.15% | -19.5 | -364.1 | -719.9 | -2142.8 | 36 |
| Python | 12 | -2.97% | +40.0 | +54.2 | +68.8 | +127.2 | 5 |
| JSON | 12 | +32.56% | -1.5 | -222.1 | -449.9 | -1360.9 | 12 |
| Long first | 4 | +7.81% | +69.5 | +33.4 | -3.8 | -152.8 | 3 |
| Long cached | 8 | +7.32% | -17.6 | -52.2 | -88.0 | -231.2 | 7 |

## Reproduction

Run from the repository root.

```powershell
python -B tools/poly5060/latency.py tools/poly5060/stage-14.csv stock tuned
python -B tools/poly5060/latency.py tools/poly5060/stage-16.csv s0b3 s4b3
```

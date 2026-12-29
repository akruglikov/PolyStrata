# Qwen4 MTP | Choosing the draft vocabulary

[Stage 4 GPU results](STAGE-4.md) cover the vocabulary comparison on three
Russian prompts, Python, JSON and a long log with this card.

## What to test first

[DmNep's Strata measurements on a GTX 1070](https://habr.com/ru/articles/1116430/)
report 35.8 tokens/s on Russian prose, 41.9 with multi-token prediction (MTP)
and 45.2 with MTP plus a Cyrillic/Latin draft vocabulary. The incremental
gain from the vocabulary was 7.9% on that setup. A 4-bit draft head with the
vocabulary reached 42.8. With the vocabulary and growing KV the author saw
46.0. For copying, MTP reduced throughput from 66 to 55 tokens/s.

The [tuned PolyStrata runs](RESULTS.md) already use MTP with window 8
and a cumulative confidence threshold of 0.48. [Growing KV](../../engine/src/poly/engine.hpp)
is enabled by default where supported. The first variable to isolate on the
RTX 5060 Ti is the vocabulary used to propose tokens. The target model
still verifies against all 248,320 rows.

## Offline check on the stage 1 outputs

The [Qwen4 default](../../engine/src/poly/qwen4.hpp) uses the first 131,072
IDs on the standard MTP path. The bundled [Cyrillic list](../../terminal/data/draft_vocab_cyrillic.bin)
has 58,963 IDs, 55.0% fewer rows. Each coverage column counts how often a
generated token ID occurs in that set, including repeated occurrences.

| Synthetic task | Token positions | Default coverage | Cyrillic coverage | Observed MTP acceptance in original runs |
|---|---:|---:|---:|---:|
| Russian explanation | 4,032 | 62.77% | 98.93% | 64.59% |
| Python implementation | 4,032 | 100.00% | 94.94% | 72.69% |
| JSON | 4,032 | 99.48% | 97.40% | 57.57% |
| Long log, Python parser | 4,032 | 100.00% | 97.12% | 79.82% |
| Total | 16,128 | 90.56% | 97.10% | 66.86% |

These are 84 completions of four repeated prompts across seven .18 runs.
The final column divides accepted proposals by all proposals logged in those
runs. The draft does not propose every output position. Membership alone
cannot predict acceptance or tokens/s. See [stage 4](STAGE-4.md#by-task) for the
measured effect on generation.

To reproduce, pass the local [measure.py](measure.py) JSONL outputs to
[vocab_coverage.py](vocab_coverage.py). The public timing CSV omits token IDs.

```sh
python tools/poly5060/vocab_coverage.py base18.jsonl baseB.jsonl profile18.jsonl small18.jsonl smallB.jsonl tune18.jsonl tuneB.jsonl
```

## RTX 5060 Ti test plan

1. Use the same tuned binary and settings with the [stage 2 switch](STAGE-2.md)
   off. Alternate the default and `--draft-vocab-file PATH` on an idle GPU.
   Use the absolute path to the bundled file and check the engine log for
   58,963 draft rows. Leave `--draft-vocab` unset.
2. Compare multiple independent Russian prompts, code, JSON and long prompts.
   Record decode tokens/s, first-token latency, total time, draft acceptance
   and correctness per task. Check whether the [indexed CUDA path](../../engine/src/poly/qwen4.cpp)
   actually saves time. Keep the default for mixed workloads pending results.
3. Compare copying with and without `--no-draft` as a separate experiment.
   Consider switching MTP by task only if the effect repeats. Test
   `--draft-head-q4` separately after isolating the vocabulary change.

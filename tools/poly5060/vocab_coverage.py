"""Compare Qwen4 draft vocabulary membership on local measure.py JSONL runs."""

import argparse
import json
import struct
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROWS = 131072  # Qwen4::guess_vocab() in this revision
VOCAB_SIZE = 248320


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--vocab", type=Path,
                        default=ROOT / "terminal/data/draft_vocab_cyrillic.bin")
    args = parser.parse_args()
    data = args.vocab.read_bytes()
    vocab = {i for (i,) in struct.iter_unpack("<i", data)}
    if (not vocab or len(vocab) * 4 != len(data)
            or min(vocab) < 0 or max(vocab) >= VOCAB_SIZE):
        parser.error("expected distinct Qwen4 token IDs in little-endian int32")

    stats = defaultdict(Counter)
    inputs = None
    for path in args.runs:
        with path.open(encoding="utf-8") as f:
            header = json.loads(next(f))
            if inputs is None:
                inputs = header["inputs"]
            if inputs != header["inputs"]:
                parser.error("prompt hashes differ across runs")
            for line in f:
                row = json.loads(line)
                if row.get("rep", -1) < 0:  # load, warmup and correctness probes
                    continue
                ids = row["ids"]
                if len(ids) != row["n"] or not all(0 <= i < VOCAB_SIZE for i in ids):
                    parser.error("invalid token sequence")
                stats[row["case"]].update(
                    requests=1, tokens=len(ids),
                    prefix=sum(i < DEFAULT_ROWS for i in ids),
                    selected=sum(i in vocab for i in ids),
                    accepted=row["accepted"], offered=row["offered"],
                )

    if not stats:
        parser.error("no measured completions")
    print(f"Draft rows: prefix={DEFAULT_ROWS} selected={len(vocab)}")
    print("case requests tokens prefix_hits prefix_% selected_hits selected_% logged_accept_%")
    for name, counts in [*stats.items(), ("all", sum(stats.values(), Counter()))]:
        n = counts["tokens"]
        rate = (f'{100 * counts["accepted"] / counts["offered"]:.2f}'
                if counts["offered"] else "n/a")
        print(name, counts["requests"], n, counts["prefix"],
              f'{100 * counts["prefix"] / n:.2f}', counts["selected"],
              f'{100 * counts["selected"] / n:.2f}', rate)


if __name__ == "__main__":
    main()

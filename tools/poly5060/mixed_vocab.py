"""Extend the shipped Qwen4 Cyrillic draft vocabulary with common source tokens."""
import argparse
import sys
from array import array
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "terminal" / "tools"
sys.path.insert(0, str(TOOLS))
from strata_tokenizer import Tokenizer


def extend(base, counts, limit):
    seen = set(base)
    if not base or len(seen) != len(base) or any(i < 0 or i >= 248320 for i in seen):
        raise ValueError("Expected unique Qwen4 vocabulary IDs")
    missing = (i for i in counts if i not in seen and 0 <= i < 248320)
    ranked = sorted(missing, key=lambda i: (-counts[i], i))
    return list(base) + ranked[:limit]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tokenizer", type=Path, help="Qwen4 tokenizer directory")
    parser.add_argument("output", type=Path, help="new draft vocabulary file")
    parser.add_argument("--extra-rows", type=int, default=4096)
    args = parser.parse_args()
    if not 1 <= args.extra_rows <= 248320:
        parser.error("--extra-rows must be in [1, 248320]")
    if sys.byteorder != "little" or array("I").itemsize != 4:
        parser.error("requires little-endian uint32")
    base = array("I", (ROOT / "terminal/data/draft_vocab_cyrillic.bin").read_bytes())
    tok = Tokenizer.from_dir(str(args.tokenizer))
    if len(tok.tokens) != 248320 or len(base) != 58963:
        parser.error("expected Qwen4 tokenizer and bundled Cyrillic list")
    counts = Counter()
    paths = sorted(TOOLS.glob("*.py"))
    for path in paths:
        counts.update(tok.encode(path.read_text(encoding="utf-8")))
    if not counts:
        parser.error("no source tokens found")
    result = array("I", extend(base, counts, args.extra_rows))
    with args.output.open("xb") as handle:
        result.tofile(handle)
    print(f"{len(paths)} files, {len(base)} -> {len(result)} rows")


if __name__ == "__main__":
    main()

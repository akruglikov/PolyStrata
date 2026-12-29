"""Compare generated prefixes across runs without printing generated text or token IDs."""
import argparse
import itertools
import json
from pathlib import Path
import statistics


def responses(path):
    result = {}
    with path.open(encoding="utf-8") as stream:
        meta = json.loads(next(stream))
        for line in stream:
            row = json.loads(line)
            if row.get("rep", -1) < 0:
                continue
            key = row["case"], row["rep"]
            if key in result or len(row["ids"]) != 192 or row["n"] != 192:
                raise ValueError(f"expected one 192-token response per task and repetition in {path}")
            result[key] = row["ids"]
    if not result:
        raise ValueError(f"missing responses in {path}")
    return meta["inputs"], result


def compare(left, right):
    inputs, first = left
    prompts, second = right
    if inputs != prompts or first.keys() != second.keys():
        raise ValueError("input prompts, tasks or repetitions differ")
    for key, a in first.items():
        b = second[key]
        count = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
        yield key[0], count


def summary(values):
    if not values:
        return "n/a | n/a | n/a"
    full = values.count(192)
    first32 = sum(n >= 32 for n in values)
    return f"{full}/{len(values)} | {statistics.median(values):g} | {first32}/{len(values)}"


def report(root, before, after, blocks):
    if len(set(blocks)) != len(blocks) or len(blocks) < 2:
        raise ValueError("use at least two distinct block letters")
    if before == after:
        pairs = itertools.combinations(blocks, 2)
    else:
        pairs = zip(blocks, blocks)
    counts = []
    for i, j in pairs:
        a = responses(root / f"{before}{i}.jsonl")
        b = responses(root / f"{after}{j}.jsonl")
        counts.extend(compare(a, b))
    overall = summary([n for _, n in counts])
    russian = summary([n for task, n in counts if task.startswith("ru")])
    return f"| {before} vs {after} | {overall} | {russian} |"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--blocks", default="ABCD")
    args = parser.parse_args()
    print("| Comparison | All identical | Median prefix | Same first 32 | Russian identical | Median prefix | Same first 32 |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    print(report(args.directory, args.before, args.after, args.blocks))

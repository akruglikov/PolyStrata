"""Compare paired request latency. Estimate intermediate times only if timestamps are absent."""
import argparse
import csv
from pathlib import Path
from statistics import mean


def pairs(path, before, after):
    samples = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            label = r["label"]
            if label[:-1] not in (before, after):
                continue
            key = (label[-1], r["case"], int(r["rep"]))
            values = samples.setdefault(key, {})
            if label[:-1] in values:
                raise ValueError(f"duplicate result for {label} {key}")
            values[label[:-1]] = r
    if not samples or before == after:
        raise ValueError("expected two different labels with paired observations")
    for key, values in sorted(samples.items()):
        if len(values) != 2:
            raise ValueError(f"unpaired result for {key}")
        a, b = values[before], values[after]
        for field in ("n", "prompt", "reused"):
            if a[field] != b[field]:
                raise ValueError(f"{key} differs in {field}")
        for r in (a, b):
            if int(r["n"]) != 192 or not 0 < float(r["ttft_ms"]) <= float(r["total_ms"]):
                raise ValueError(f"expected valid timings for a 192-token request at {key}")
            if "token32_ms" in r or "token64_ms" in r:
                times = [float(r[k]) for k in ("ttft_ms", "token32_ms", "token64_ms", "total_ms")]
                if not all(x <= y for x, y in zip(times, times[1:])):
                    raise ValueError(f"non-monotone timestamps at {key}")
        yield a, b


def elapsed(r, n):
    if n in (32, 64) and f"token{n}_ms" in r:
        return float(r[f"token{n}_ms"])
    first = float(r["ttft_ms"])
    return first + (n - 1) * (float(r["total_ms"]) - first) / 191


def table(data):
    selections = [
        ("All", data),
        ("Russian", [(a, b) for a, b in data if a["case"].startswith("ru")]),
        ("Python", [(a, b) for a, b in data if a["case"] == "code"]),
        ("JSON", [(a, b) for a, b in data if a["case"] == "data"]),
        ("Long first", [(a, b) for a, b in data if a["case"] == "long" and int(a["reused"]) == 0]),
        ("Long cached", [(a, b) for a, b in data if a["case"] == "long" and int(a["reused"]) > 0]),
    ]
    modes = {"token32_ms" in r for pair in data for r in pair}
    if len(modes) != 1:
        raise ValueError("expected consistent timing columns")
    note = "" if modes.pop() else " est."
    yield f"| Task | Pairs | Decode change | First (ms) | 32{note} (ms) | 64{note} (ms) | 192 (ms) | Wins at 192 |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    for name, rows in selections:
        if not rows:
            continue
        x, y = zip(*rows)
        speed = sum(float(r["decode_ms"]) for r in x) / sum(float(r["decode_ms"]) for r in y) - 1
        changes = [mean(elapsed(b, n) - elapsed(a, n) for a, b in rows) for n in (1, 32, 64, 192)]
        wins = sum(float(b["total_ms"]) < float(a["total_ms"]) for a, b in rows)
        cols = " | ".join(f"{v:+.1f}" for v in changes)
        yield f"| {name} | {len(rows)} | {speed:+.2%} | {cols} | {wins} |"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("before")
    parser.add_argument("after")
    args = parser.parse_args()
    print("\n".join(table(list(pairs(args.csv, args.before, args.after)))))

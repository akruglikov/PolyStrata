"""Pair single-sequence engine profile messages with measure.py requests."""

import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
from statistics import mean


def gpu_samples(path):
    with path.open(encoding="ascii") as f:
        for row in csv.reader(f, skipinitialspace=True):
            if len(row) not in (5, 6) or not row[-1]:  # optional free VRAM, interrupted final sample
                continue
            stamp = datetime.strptime(row[0], "%Y/%m/%d %H:%M:%S.%f").timestamp()
            yield stamp, [float(value) for value in row[1:5]]


def decode_rows(label):
    base = Path(label)
    records = [json.loads(line) for line in Path(label + ".jsonl").read_text().splitlines()]
    samples = list(gpu_samples(Path(label + ".gpu.csv"))) if "first_time" in records[2] else []
    profiles = []
    with Path(label + ".log").open(encoding="utf-8", errors="replace") as log:
        for line in log:
            if line.startswith("poly-swap-profile "):
                fields = (part.split("=") for part in line.split()[1:])
                profiles.append({key: float(value) for key, value in fields})
    if len(profiles) != len(records) - 2:
        raise ValueError("expected one profile per request including warmup and probes")
    for record, stats in zip(records[2:], profiles):
        if stats["tokens"] != record["n"] or abs(stats["decode_ms"] - record["decode_ms"]) > 0.06:
            raise ValueError("request/profile mismatch")
        if record["rep"] < 0:
            continue
        stats["rank_ms"] = sum(stats[k] for k in ("kick_ms", "take_ms", "fallback_ms"))
        if "first_time" in record:
            window = [values for stamp, values in samples if record["first_time"] <= stamp <= record["done_time"]]
            if not window:
                raise ValueError("no GPU samples during " + record["case"])
            stats["samples"] = len(window)
            for name, values in zip(("gpu_pct", "memory_pct", "sm_mhz", "power_w"), zip(*window)):
                stats[name] = round(mean(values), 2)
        yield dict(label=base.name, case=record["case"], rep=record["rep"], **stats)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", nargs="+")
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    rows = []
    for label in args.labels:
        run = list(decode_rows(label))
        rows.extend(run)
        def total(key):
            return sum(row[key] for row in run)
        print(f"{Path(label).name}: {1000 * total('tokens') / total('decode_ms'):.2f} tok/s, "
              f"rank {total('rank_ms') / total('tokens'):.3f} ms/token "
              f"({100 * total('rank_ms') / total('decode_ms'):.2f}% of decode), "
              f"sync {total('sync_ms') / total('tokens'):.3f} ms/token, "
              f"HtoD {total('htod_bytes') / total('tokens') / 2**20:.2f} MiB/token")
    if args.csv:
        with args.csv.open("x", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()

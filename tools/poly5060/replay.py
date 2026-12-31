"""Time a recorded text answer and check the actual MTP schedule before comparing rates."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile


def extract_steps(stdout, repeats, decoded):
    """Split the optional solo-step trace at the end of each recorded answer."""
    lines, runs, steps = [], [], []
    for line in stdout.splitlines():
        if line.startswith("TTRACE "):
            step = json.loads(line[7:])
            if step["kind"] != "slow_step" or step["mode"] != "solo":
                raise ValueError("expected only solo slow-step events")
            steps.append(step)
        else:
            if sum(step["tokens"] for step in steps) != decoded:
                raise ValueError("trace does not cover the entire decode")
            runs.append(steps)
            lines.append(line)
            steps = []
    if steps or len(runs) != repeats:
        raise ValueError("wrong number of traced answers")
    return "\n".join(lines), runs


def extract(stdout, stderr, answer, repeats):
    lines = stdout.strip().splitlines()
    if len(lines) != repeats or any(line.strip() != answer for line in lines):
        raise ValueError("engine did not reproduce all recorded IDs")
    timings = re.findall(r"follow: decode_ms=([\d.]+) schedule=([\d/,]+)", stderr)
    counts = re.findall(r"decode-only: experts from VRAM [\d.]+% \((\d+)/(\d+)\), "
                        r"CPU experts ([\d.]+) ms/gen-token, router wait ([\d.]+) ms/gen-token, "
                        r"(\d+) experts swapped", stderr)
    if len(timings) != repeats or len(counts) != repeats:
        raise ValueError("missing per-request metrics, check the build and answer length")
    rows = []
    for (ms, schedule), (hits, lookups, cpu, wait, swaps) in zip(timings, counts):
        offered, accepted = map(int, schedule.rstrip(",").split(",")[-1].split("/"))
        if int(swaps) or not int(lookups) or float(ms) <= 0:
            raise ValueError("expected a frozen MoE run with positive decode time")
        rows.append(dict(decode_ms=float(ms), schedule=hashlib.sha256(schedule.encode()).hexdigest(),
                         offered=offered, accepted=accepted, hits=int(hits), lookups=int(lookups),
                         cpu_ms=float(cpu), wait_ms=float(wait)))
    return rows


def signature(report):
    """Only compare warmed requests that executed the same recorded work."""
    runs = report["runs"][1:]
    schedules = {(r["schedule"], r["hits"], r["lookups"]) for r in runs}
    if len(runs) < 2 or len(schedules) != 1:
        raise ValueError("different warm draft schedules or expert counts, do not compare timings")
    return report["recording"], report["profile"], schedules.pop()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("exe", type=Path)
    p.add_argument("config", type=Path)
    p.add_argument("recording", type=Path, help="measure.py JSONL made with --record-inputs")
    p.add_argument("--case", default="code")
    p.add_argument("--rep", default=0, type=int)
    p.add_argument("--repeat", type=int, default=7, choices=range(3, 101), metavar="3..100")
    p.add_argument("--profile", type=Path, required=True, help="read-only seed expert profile")
    p.add_argument("--phases", action="store_true")
    p.add_argument("--steps", action="store_true", help="record solo step timings in the local report")
    p.add_argument("--compare", type=Path, help="reference replay JSON to check before comparing rates")
    a = p.parse_args()
    with a.recording.open(encoding="utf-8") as src:
        row, = [r for r in map(json.loads, src) if r.get("case") == a.case and r["rep"] == a.rep]
    if "input_ids" not in row or row["n"] != len(row["ids"]) or row["n"] < 2:
        p.error("need a recording with --record-inputs and at least two generated tokens")
    cfg = json.loads(a.config.read_text(encoding="utf-8-sig"))
    args = list(cfg["args"])
    if "--expert-profile" in args:
        index = args.index("--expert-profile")
        del args[index:index+2]
    exe = a.exe.resolve()
    env = dict(os.environ)
    if a.steps:
        env["STRATA_TRACE_EVENTS"] = "0"
        env["STRATA_TRACE_SLOW_STEP_MS"] = "0.01"
    if a.phases:
        env["STRATA_POLY_PHASE_PROF"] = "1"
        env["STRATA_POLY_PHASE_PROF_JSON"] = str(Path(a.label+".phases.json").resolve())
    log = Path(a.label+".log")
    with log.open("x", encoding="utf-8") as err, tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        profile = tmp / "seed.prof"
        shutil.copyfile(a.profile, profile)
        cmd = [exe, *args, "--expert-profile", profile, "--max-new", str(row["n"]),
               "--repeat-follow", str(a.repeat), "--temperature", "0", "--seed", "42"]
        for flag, ids in [("--tokens", row["input_ids"]), ("--follow", row["ids"])]:
            path = tmp / (flag[2:]+".txt")
            path.write_text(",".join(map(str, ids)), encoding="ascii")
            cmd.extend([flag, "@"+str(path)])
        proc = subprocess.run(cmd, cwd=exe.parent, env=env, text=True, stdout=subprocess.PIPE,
                              stderr=err, check=True)
    answer = ",".join(map(str, row["ids"]))
    stdout = proc.stdout
    if a.steps:
        stdout, traces = extract_steps(stdout, a.repeat, row["n"] - 1)
    rows = extract(stdout, log.read_text(encoding="utf-8", errors="replace"), answer, a.repeat)
    if a.steps:
        for run, steps in zip(rows, traces):
            if (sum(s["rows"] - 1 for s in steps) != run["offered"] or
                    sum(s["tokens"] - 1 for s in steps) != run["accepted"]):
                raise ValueError("traced window sizes disagree with the draft schedule")
            run["steps"] = steps
    warm = rows[1:]
    times = [r["decode_ms"] for r in warm]
    report = dict(case=a.case, rep=a.rep, n=row["n"],
                  recording=hashlib.sha256(str((row["input_ids"], row["ids"])).encode()).hexdigest(),
                  binary=hashlib.sha256(exe.read_bytes()).hexdigest(),
                  profile=hashlib.sha256(a.profile.read_bytes()).hexdigest(),
                  args=args, env={k:v for k,v in env.items() if k.startswith("STRATA_")},
                  warm_tps=(row["n"]-1)/statistics.mean(times)*1000,
                  cv_pct=100*statistics.stdev(times)/statistics.mean(times), runs=rows)
    try:
        signature(report)
        report["stable"] = True
    except ValueError:
        report["stable"] = False
    with Path(a.label+".json").open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2)
    if not report["stable"]:
        raise SystemExit("different warm draft schedules or expert counts, do not compare timings")
    print(a.label, "warm t/s %.2f, CV %.2f%%" % (report["warm_tps"], report["cv_pct"]))
    if a.compare:
        reference = json.loads(a.compare.read_text(encoding="utf-8"))
        if signature(report) != signature(reference):
            raise SystemExit("recording, profile, draft schedule or expert counts differ")
        print("relative throughput %+.2f%%" % (100 * (report["warm_tps"]/reference["warm_tps"] - 1)))


if __name__ == "__main__":
    main()

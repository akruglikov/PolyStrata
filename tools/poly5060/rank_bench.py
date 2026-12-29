"""Run paired CPU-only tests using the swap_rank_bench.cpp executable."""

import argparse
import csv
import os
from pathlib import Path
from statistics import median
import subprocess

EXPECTED = dict(no_reuse=0, sparse_reuse=46, full_reuse=2000,
                three_kicks=46, sparse_gap=46, full_gap=2000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    sums = {}
    stats = {case: {'0': [], '1': []} for case in EXPECTED}
    with args.output.open('x', encoding='ascii', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['launch', 'mode', 'scenario', 'steps', 'reused', 'us_per_step', 'checksum'])
        for i, mode in enumerate('0110100101101001', 1):
            env = dict(os.environ, STRATA_POLY_SMALL_SWAP='1', STRATA_POLY_SYNC_RANK=mode,
                       STRATA_POLY_SWAP_PROFILE='0')
            result = subprocess.run([str(args.exe.resolve())], capture_output=True, text=True,
                                    env=env, timeout=60)
            if result.returncode:
                raise RuntimeError(result.stderr)
            lines = result.stdout.splitlines()
            if len(lines) != len(EXPECTED):
                raise ValueError('incomplete run')
            for case, line in zip(EXPECTED, lines):
                name, scenario, steps, hits, us, checksum = line.split(',')
                if (name != ('async', 'foreground')[int(mode)] or scenario != case or
                        int(steps) != 2000 or int(hits) != (0 if mode == '1' else EXPECTED[case])):
                    raise ValueError('invalid run: ' + line)
                if sums.setdefault(case, checksum) != checksum:
                    raise ValueError('different expert pairs: ' + case)
                out.writerow([i, *line.split(',')])
                stats[case][mode].append(float(us))
            f.flush()

    print('scenario async_us foreground_us time_change')
    for case, times in stats.items():
        a, b = median(times['0']), median(times['1'])
        print(f'{case} {a:.2f} {b:.2f} {100 * (b / a - 1):+.1f}%')


if __name__ == '__main__':
    main()

"""Read measure.py's JSONL files. Exclude warmup and correctness probes."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median

def total(rows, key):
    return sum(r[key] for r in rows)

def rate(rows):
    return 1000 * total(rows, "n") / total(rows, "decode_ms")

def common(a,b):
    return next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y), min(len(a),len(b)))

def read(name):
    records = [json.loads(s) for s in Path(name+".jsonl").read_text().splitlines()]
    info, load = records[:2]
    data = [r for r in records[2:] if r["rep"]>=0]
    checks = [r for r in records[2:] if r["rep"]==-2]
    width=len(info["inputs"])
    assert width and len(data)>=width and len(data)%width==0
    assert [r["case"] for r in data]==list(info["inputs"])*(len(data)//width)
    return info, load["load_s"], data, checks

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("labels",nargs="+",help="first label is the comparison baseline")
    p.add_argument("--csv",type=Path)
    args=p.parse_args()
    table=[]
    ref,_,first,_=read(args.labels[0])
    width=len(ref["inputs"])
    for label in args.labels:
        info,load,rows,checks=read(label)
        assert info["inputs"]==ref["inputs"], "prompt hashes differ"
        assert [(r["case"],r["rep"],r["n"],r["prompt"]) for r in rows] == [
            (r["case"],r["rep"],r["n"],r["prompt"]) for r in first], "sample mismatch"
        short=[r for r in rows if r["case"]!="long"]
        cold=[r for r in rows if r["case"]=="long" and not r["reused"]]
        cached=[r for r in rows if r["case"]=="long" and r["reused"]]
        def tt(r):
            return round(median(x["ttft_ms"] for x in r)) if r else "-"
        pairs=[common(a["ids"],b["ids"]) for a,b in zip(first,rows)]
        print(f'{label} load={load:.1f}s n={total(rows,"n")} speed={rate(rows):.2f}'
              f' ({rate(rows)/rate(first)-1:+.1%}) ms/tok={1000/rate(rows):.2f}'
              f' wall={total(rows,"total_ms")/1000:.2f}s')
        print(f'  TTFT ms short={tt(short)} long first={tt(cold)} reused={tt(cached)}'
              f' hits={total(rows,"hits")/total(rows,"lookups"):.2%}'
              f' MTP={total(rows,"accepted")/total(rows,"offered"):.2%}'
              f' exact={sum(a["ids"]==b["ids"] for a,b in zip(first,rows))}/{len(rows)}'
              f' prefix={median(pairs):g} checks={len(checks)}')
        print("  rounds", " ".join(f"{rate(rows[j:j+width]):.2f}" for j in range(0,len(rows),width)))
        for case in info["inputs"]:
            rs=[r for r in rows if r["case"]==case]
            speeds=[r["tps"] for r in rs]
            print(f'  {case:6} {rate(rs):.2f} [{min(speeds):.2f}..{max(speeds):.2f}]')
        for row in rows:
            table.append(dict(label=label,**{k:v for k,v in row.items() if k!="ids"}))
    if args.csv:
        with args.csv.open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=table[0].keys())
            w.writeheader()
            w.writerows(table)

if __name__=="__main__":
    main()

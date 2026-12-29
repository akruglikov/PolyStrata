"""Decode the fixed post-benchmark probes with the input tokenizer."""
import argparse
import json
from pathlib import Path
import sys

p=argparse.ArgumentParser()
p.add_argument("config",type=Path)
p.add_argument("--tools",type=Path,required=True)
p.add_argument("labels",nargs="+")
a=p.parse_args()
sys.path.insert(0,str(a.tools.resolve()))
from strata_tokenizer import Tokenizer
tok=Tokenizer.from_dir(json.loads(a.config.read_text(encoding="utf-8-sig"))["tokenizer"])
standard={"check_sum":"78","check_copy":"ZETA-831","check_json":'{"ok":true}'}
success=True
for label in a.labels:
    rec=[json.loads(s) for s in Path(label+".jsonl").read_text().splitlines()][2:]
    expected=standard.copy()
    if any(r["case"]=="ru_story" for r in rec):
        expected["check_ru"]="берёза"
    got={r["case"]:tok.decode(r["ids"]).removesuffix("<|im_end|>").strip() for r in rec if r["rep"]==-2}
    good=sum(got.get(k)==v for k,v in expected.items())
    print(label,good,"/",len(expected),repr(got))
    success=success and got==expected
sys.exit(0 if success else 1)

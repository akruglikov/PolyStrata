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
    meta,load,*rec=[json.loads(s) for s in Path(label+".jsonl").read_text(encoding="utf-8").splitlines()]
    expected=standard.copy()
    if any(r["case"]=="code_csv" for r in rec):
        expected.update(check_product="221", check_sort="[1,4,9,12]", check_slice="bd", check_filter="9",
                        check_ru_case="МАЯК", check_ru_pick="Псков", check_ru_math="43",
                        check_object='{"city":"Тула","id":21}')
    if any(r["case"]=="ru_story" for r in rec):
        expected["check_ru"]="берёза"
    got={r["case"]:tok.decode(r["ids"]).removesuffix("<|im_end|>").strip() for r in rec if r["rep"]==-2}
    good=sum(got.get(k)==v for k,v in expected.items())
    print(label,good,"/",len(expected),repr(got))
    success=success and got==expected
    turns = [r for r in rec if r["case"] in ("log", "followup")]
    if meta.get("dialogue") or turns:
        answered = sum(bool(r.get("finished_thinking") and r.get("answer_ok")) for r in turns)
        rounds = meta.get("rounds", len(turns)//2)
        complete = rounds > 0 and [(r["rep"], r["case"]) for r in turns] == [
            (i,key) for i in range(rounds) for key in ("log","followup")]
        print(label, "dialogue", answered, "/", len(turns), "correct")
        success = success and complete and answered == len(turns)
sys.exit(0 if success else 1)

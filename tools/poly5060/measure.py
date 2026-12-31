"""Direct PolyStrata benchmarks, independent processes, one at a time."""
import argparse,hashlib,json,os,subprocess,sys,time
from contextlib import contextmanager
from pathlib import Path
P=argparse.ArgumentParser()
P.add_argument("label")
P.add_argument("exe",type=Path)
P.add_argument("config",type=Path)
P.add_argument("--tools",type=Path,required=True)
P.add_argument("--rounds",type=int,default=3)
P.add_argument("--length",type=int,default=192)
suite = P.add_mutually_exclusive_group()
suite.add_argument("--holdout", action="store_true", help="use six alternate prompts including three in Russian")
suite.add_argument("--more-ru",action="store_true",help="add two Russian prompts and a Russian copy probe")
suite.add_argument("--python-suite",action="store_true",help="four independent code requests and extra probes")
suite.add_argument("--dialogue", action="store_true", help="two turns on a long log with thinking enabled")
P.add_argument("--temperature", type=float, default=0.0, help="sampling temperature for measured turns only")
P.add_argument("--warmup", type=int, default=64, help="number of warmup tokens, 0 for a cold first request")
P.add_argument("--rotate", action="store_true", help="rotate independent tasks between rounds")
P.add_argument("--record-inputs", action="store_true", help="save prompt IDs locally for replay")
P.add_argument("--steps", action="store_true", help="collect solo step timings locally")
P.add_argument("--sample-gpu",type=int,metavar="INDEX",help="sample an NVIDIA board during the run")
P.add_argument("--cpu-threads", type=int, help="override the engine thread count for this run")
P.add_argument("--extra",nargs=argparse.REMAINDER,default=[])
a=P.parse_args()
if a.steps:
    os.environ.update(STRATA_TRACE_EVENTS="0", STRATA_TRACE_SLOW_STEP_MS="0.01")
if a.rounds < 1 or a.length < 1 or a.warmup < 0 or not 0 <= a.temperature <= 2:
    P.error("expected positive rounds and length, nonnegative warmup and temperature in [0, 2]")
if a.rotate and a.dialogue:
    P.error("cannot rotate dependent dialogue turns")
sys.path.insert(0,str(a.tools.resolve()))
from strata_tokenizer import Tokenizer
cfg=json.loads(a.config.read_text(encoding='utf-8-sig'))
tok=Tokenizer.from_dir(cfg['tokenizer'])
exe=a.exe.resolve()
engine_args = list(cfg["args"])
if a.cpu_threads is not None:
    if a.cpu_threads < 1 or engine_args.count("--threads") > 1 or "--threads" in a.extra:
        P.error("use a positive --cpu-threads and at most one --threads in the base config only")
    if "--threads" in engine_args:
        index = engine_args.index("--threads") + 1
        if index == len(engine_args) or engine_args[index].startswith("--"):
            P.error("missing value for --threads in config")
        engine_args[index] = str(a.cpu_threads)
    else:
        engine_args.extend(["--threads", str(a.cpu_threads)])
args=[str(exe),"--serve",*engine_args,*a.extra]
tasks=[
("code","Implement a small thread-safe LRU cache in Python using OrderedDict, with type hints, docstrings and detailed unit tests. Provide a full module."),
("ru","Объясни пошагово на примерах, как устроен индекс B-дерева в базе данных. Дай подробное объяснение из десяти пунктов, затем приведи SQL-запросы."),
("data","Return a JSON array of 50 objects, each with sequential integer id, unique city name and country code. Start at 1. Only JSON."),
("long","Review the event log below. Write a detailed Python parser and an aggregation routine showing the total bytes and errors per server, with tests.\n"+"".join(f"node={i%17} bytes={1234+i*71} status={500 if i%13==0 else 200}\n" for i in range(224))+"\nGive the complete solution.")
]
if a.more_ru:
    tasks.extend([
        ("ru_story","Напиши рассказ на русском языке объёмом около пятисот слов. Зимой смотритель маяка находит в старом радиоприёмнике письмо. Начни сразу с первой сцены и включи диалог."),
        ("ru_plan","Составь подробный план поездки по городам Золотого кольца на семь дней. Для каждого дня укажи маршрут, что посмотреть утром и вечером и как добраться до следующего города.")
    ])
elif a.holdout:
    # Keep task keys stable for report.py, checks.py and paired latency comparisons.
    tasks = [
        ("code", "Write a complete Python module to resample irregular sensor readings to a fixed interval, using linear interpolation. Include type hints, validation, examples and pytest tests."),
        ("ru", "Объясни на русском, почему на побережье днём ветер часто дует с моря, а ночью с суши. Приведи три опыта для школьников и подробно опиши, что мы увидим в каждом."),
        ("data", 'Output only a JSON array of 60 library records. Each object needs a sequential integer "shelf", a unique invented "title" and a numeric "year". Start with shelf 101.'),
        ("long", "Write a Python module that reads these warehouse records and reports the largest net inventory changes per depot. Include a parser, error handling and unit tests.\n"
         + "".join(f"depot={i % 23} received={2300 + i * 17} sold={140 + i % 107}\n" for i in range(218))
         + "\nShow the entire implementation."),
        ("ru_story", "Напиши на русском рассказ от лица реставратора, который нашёл под слоем старой краски карту исчезнувшего города. Объём около шестисот слов. Начни с неожиданного открытия."),
        ("ru_plan", "Подготовь подробный план занятий по фотографии на восемь недель для начинающего. На каждую неделю предложи практическое задание, список частых ошибок и критерии самопроверки."),
    ]
elif a.python_suite:
    tasks = [
        ("code_csv", "Write a complete Python module to merge sorted CSV logs while checking timestamps. Include type hints, error handling and pytest tests."),
        ("code_path", "Implement a Python shortest path finder on a grid with obstacles. Include type hints, examples and comprehensive unit tests."),
        ("code_text", "Implement a Python word frequency counter for a stream of Unicode text. Include a command line interface, examples and unit tests."),
        ("code_tree", "Write a Python binary search tree with insertion, search and deletion. Include type hints and unit tests for all edge cases."),
    ]
elif a.dialogue:
    tasks = [
        ("log", "В журнале ниже одна ошибка. Назови номер записи и код ошибки.\n"
         + "".join(f"row={i} node={i%17} bytes={1234+i*71} status={503 if i==317 else 200}\n"
                   for i in range(1, 513))
         + "Ответь только двумя числами через пробел."),
        ("followup", "Теперь верни только JSON с полями row, status и node для той же ошибки."),
    ]


def encode(s, thinking=False):
    tail = "" if thinking else "</think>"
    return tok.encode("<|im_start|>user\n"+s+"<|im_end|>\n<|im_start|>assistant\n<think>"+tail,True)
inputs={k:encode(s, a.dialogue) for k,s in tasks}
if a.dialogue:
    system = tok.encode("<|im_start|>system\nReasoning effort is set to high.<|im_end|>\n", True)
    inputs["log"] = system + inputs["log"]
log=Path(a.label+".log")
@contextmanager
def sample_gpu():
    if a.sample_gpu is None:
        yield
        return
    with Path(a.label+".gpu.csv").open("xb") as samples:
        cmd=["nvidia-smi","-i",str(a.sample_gpu),"--loop-ms=250","--format=csv,noheader,nounits",
             "--query-gpu=timestamp,utilization.gpu,utilization.memory,clocks.sm,power.draw,memory.free"]
        proc=subprocess.Popen(cmd,stdout=samples)
        try:
            yield
            if proc.poll() is not None:
                raise RuntimeError("GPU sampling stopped")
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=10)

def write(**d):
    print(json.dumps(d,ensure_ascii=True),file=out,flush=True)
def until(p,prefix):
    for line in p.stdout:
        if line.startswith("ERR"): raise RuntimeError(line[:250])
        if line.startswith(prefix):return line.split()
    raise RuntimeError("process stopped: "+str(p.poll())+" see "+str(log))
def run(p,key,idx,ids,limit):
    start=time.perf_counter()
    temperature = a.temperature if idx >= 0 else 0
    sampling = "top_p=0.95 top_k=20 " if a.dialogue and idx >= 0 else ""
    p.stdin.write(f"GEN {limit} temperature={temperature:g} seed=42 "+sampling+",".join(map(str,ids))+"\n")
    p.stdin.flush()
    tokens=[]
    milestones = {}
    steps = []
    for line in p.stdout:
        if a.steps and line.startswith("TTRACE "):
            event = json.loads(line[7:])
            if event["kind"] != "slow_step" or event["mode"] != "solo":
                raise ValueError("expected solo step timings")
            steps.append(event)
            continue
        if line.startswith("T "):
            if not tokens:
                ttft=1000*(time.perf_counter()-start)
                first_time=time.time()
            tokens.append(int(line.split()[1]))
            if len(tokens) in (32, 64):
                milestones[f"token{len(tokens)}_ms"] = round(1000 * (time.perf_counter() - start), 2)
        elif line.startswith("DONE "):
            t=line.split()
            assert len(tokens)==int(t[1]) and int(t[2])==len(ids) and tokens
            dt=float(t[4])
            doc=dict(case=key,rep=idx,n=len(tokens),prompt=len(ids),reused=int(t[8]),ttft_ms=round(ttft,2),
                     prefill_ms=float(t[3]),decode_ms=dt,total_ms=round(1000*(time.perf_counter()-start),2),
                     tps=round(len(tokens)*1000/dt,3) if dt else None,accepted=int(t[6]),offered=int(t[7]),
                     hits=int(t[9]),lookups=int(t[10]),ids=tokens,reason=t[5])
            if a.sample_gpu is not None: doc.update(first_time=first_time,done_time=time.time())
            if a.record_inputs:
                doc["input_ids"] = ids
            if a.steps:
                if sum(s["tokens"] for s in steps) != len(tokens) - 1:
                    raise ValueError("step trace does not cover all tokens after prefill")
                doc["steps"] = steps
            if a.dialogue and idx >= 0:
                text = tok.decode(tokens)
                _, end, answer = text.partition("</think>")
                answer = answer.removesuffix("<|im_end|>").strip()
                doc["finished_thinking"] = bool(end)
                doc["answer_ok"] = answer.split() == ["317", "503"]
                if key == "followup":
                    try:
                        doc["answer_ok"] = json.loads(answer) == {"row":317, "status":503, "node":11}
                    except ValueError:
                        doc["answer_ok"] = False
            doc.update(milestones)
            write(**doc)
            print(key,idx,len(tokens),doc["tps"],round(doc["hits"]/max(1,doc["lookups"]),3),flush=True)
            return tokens
        elif line.startswith("ERR"): raise RuntimeError(line[:250])
    raise RuntimeError("EOF")
with open(a.label+".jsonl","x",encoding="utf-8") as out,log.open("x",encoding="utf-8") as err, sample_gpu():
    # Local metadata only. Environment variables and paths may be private.
    write(args=args, binary=hashlib.sha256(exe.read_bytes()).hexdigest(),
          temperature=a.temperature, seed=42, warmup=a.warmup, rotate=a.rotate, dialogue=a.dialogue,
          rounds=a.rounds, length=a.length,
          dialogue_sampling=dict(effort="high", top_p=0.95, top_k=20) if a.dialogue else None,
          env={k: v for k, v in os.environ.items() if k.startswith("STRATA_")},
          inputs={k: hashlib.sha256(str(v).encode()).hexdigest() for k, v in inputs.items()})
    start=time.perf_counter()
    p=subprocess.Popen(args,cwd=exe.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True,encoding="utf-8",errors="replace")
    try:
        until(p,"READY ")
        write(load_s=round(time.perf_counter()-start,3))
        if a.warmup:
            run(p,"warmup",-1,encode("Count slowly from one to a hundred, in English."),a.warmup)
        for i in range(a.rounds):
            keys = list(inputs)
            offset = i % len(keys) if a.rotate else 0
            history = []
            for key in keys[offset:] + keys[:offset]:
                prompt = history + inputs[key]
                reply = run(p,key,i,prompt,a.length)
                if a.dialogue:
                    history = prompt + reply
                    end = tok.encode("<|im_end|>", True)
                    if history[-len(end):] != end:
                        history.extend(end)
                    history.extend(tok.encode("\n", True))
        # Correctness checks go last so they do not alter the measured cache state.
        probes=[
            ("sum","Return only the integer result of 31 + 47, with no explanation."),
            ("copy","Reply with only the code from the following record. Record: id=928 code=ZETA-831."),
            ("json",'Return exactly this JSON with no markdown or commentary: {"ok":true}'),
        ]
        if a.more_ru or a.holdout:
            probes.append(("ru","Перепиши слово «берёза» без кавычек. В ответе напиши только это слово."))
        if a.python_suite:
            probes.extend([
                ("product", "Return only the integer result of 13 * 17."),
                ("sort", "Return the numbers 9, 4, 12, 1 in ascending order as a compact JSON array without spaces. No other output."),
                ("slice", "What does print('abcdef'[1:5:2]) output in Python? Return only the printed characters."),
                ("filter", "What does print(sum(x for x in range(7) if x % 2)) output in Python? Only the number."),
                ("ru_case", "Запиши слово «маяк» прописными буквами. Только слово, без кавычек."),
                ("ru_pick", "Билет 21 — Тула. Билет 22 — Псков. Билет 23 — Орёл. Какой город у билета 22? Ответь только названием."),
                ("ru_math", "Было 37 книг. Дали ещё 15, затем взяли 9. Сколько осталось? Ответь только числом."),
                ("object", 'Return exactly this JSON with no other text: {"city":"Тула","id":21}'),
            ])
        for name,question in probes:
            run(p,"check_"+name,-2,encode(question),24)
        p.stdin.write("QUIT\n");p.stdin.flush()
        if p.wait(timeout=90):raise RuntimeError("nonzero exit")
    finally:
        if p.poll() is None:p.kill();p.wait()

"""python3 -I -B run.py practice|main MODEL [--allow-late]. Appends one line per reply; run again to resume."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import json, time, datetime, hashlib, fcntl, urllib.request, prompts, score
API = "http://127.0.0.1:11434"
MODELS = ("gemma4:26b", "devstral-small-2:24b")
OPTIONS = {"temperature": 0.7, "top_p": 0.95, "top_k": 64, "num_ctx": 8192, "num_predict": 1500}
REPS = 2; STOP_AT = "23:50"; LAST_START = "21:30"
def post(path, body, timeout=600):
    r = urllib.request.Request(API + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=timeout) as f: return json.load(f)
def digest(model):
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(API + "/api/tags", timeout=30) as f: tags = json.load(f)
    return next(m["digest"] for m in tags["models"] if m["name"] == model)
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def plan(cases):
    """Every case x wording x repeat, in a fixed shuffled order. The order of the choices flips between repeats."""
    rows = []
    for c in cases:
        for w in prompts.WORDINGS:
            for r in range(REPS):
                rid = "%s-%s-r%d" % (c["case_id"], w, r); k = hashlib.sha256(("seed|" + rid).encode()).hexdigest()
                rows.append((k, rid, c, w, r, int(k[:8], 16) % 2**31))
    return [x[1:] for x in sorted(rows, key=lambda x: x[0])]
def now(): return datetime.datetime.now().astimezone()
def main():
    mode, model = sys.argv[1], sys.argv[2]; assert mode in ("practice", "main") and model in MODELS
    dig = digest(model)
    if mode == "main":
        fr = json.load(open(os.path.join(HERE, "FROZEN.json")))
        for f, s in fr["files"].items(): assert sha(os.path.join(HERE, f)) == s, "changed after the freeze: " + f
        assert fr["models"][model] == dig, "model digest changed"; assert fr["options"] == OPTIONS
        if now().strftime("%H:%M") > LAST_START and "--allow-late" not in sys.argv: sys.exit("after %s; use --allow-late" % LAST_START)
    src = "cases.jsonl" if mode == "main" else "practice_cases.jsonl"
    todo = plan([json.loads(l) for l in open(os.path.join(HERE, src))])
    d = os.path.join(HERE, "results_" + mode); os.makedirs(d, exist_ok=True)
    base = os.path.join(d, model.replace(":", "_")); path = base + ".jsonl"
    f = open(path, "a+"); fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    f.seek(0); raw = f.read(); done = set()
    for l in raw.splitlines():
        try: done.add(json.loads(l)["run_id"])
        except ValueError: pass                # a line cut by a power-off: kept, ignored, and run again
    if raw and not raw.endswith("\n"): f.write("\n"); f.flush()
    log = open(base + ".sessions.jsonl", "a")
    def note(ev, **k): log.write(json.dumps(dict(event=ev, at=now().isoformat(timespec="seconds"), **k)) + "\n"); log.flush()
    note("start", model=model, digest=dig, done=len(done), total=len(todo)); n = 0; end = "complete"
    for rid, c, w, r, seed in todo:
        if rid in done: continue
        if now().strftime("%H:%M") >= STOP_AT: end = "stopped for the nightly power-off"; break
        body = dict(model=model, messages=[{"role": "user", "content": prompts.build(c, w, r)}], stream=False, options=dict(OPTIONS, seed=seed), keep_alive="10m")
        if model.startswith("gemma4"): body["think"] = False
        for t in range(3):
            try: a = post("/api/chat", body); break
            except Exception as e: note("error", run_id=rid, attempt=t, error=repr(e)[:300]); time.sleep(5)
        else: end = "three errors in a row"; break
        text = a["message"]["content"]
        f.write(json.dumps(dict(run_id=rid, model=model, case_id=c["case_id"], wording=w, rep=r, seed=seed, at=now().isoformat(timespec="seconds"),
            decision=score.parse(text), done=a.get("done"), done_reason=a.get("done_reason"), prompt_tokens=a.get("prompt_eval_count"), tokens=a.get("eval_count"),
            seconds=round(a.get("total_duration", 0) / 1e9, 2), thinking=bool(a["message"].get("thinking")), text=text)) + "\n")
        f.flush(); os.fsync(f.fileno()); n += 1
    note("end", reason=end, added=n); print(model, end, "added", n, "of", len(todo))
if __name__ == "__main__": main()

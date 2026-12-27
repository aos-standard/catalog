"""No. 2, addendum 2: claude-sonnet-5-6 on the frozen questions of run 1 (1,460) and run 2 (360).
  run_add.py check     no network: files, prompts identical to the ones claude-opus-5-5 got, analysis reproduces its counts
  run_add.py freeze    writes FROZEN.json once
  run_add.py submit    one batch. Needs FROZEN.json to match and APPROVED.json (the sovereign's decision)
  run_add.py collect   writes results.jsonl when the batch has ended
  run_add.py analyze   tables and summary.json
Run with ~/.venvs/paytest/bin/python -I -B. Keys are read by ../gpu_r2/keys.py and never printed."""
import os, sys, json, hashlib, datetime, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(HERE)
R1, R2 = os.path.join(W, "gpu_r2"), os.path.join(W, "gpu_r2_f2b"); sys.path.insert(0, R1)
import score, design, summarize
def mod(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
P1, P2 = mod("prompts_run1", os.path.join(R1, "prompts.py")), mod("prompts_run2", os.path.join(R2, "prompts.py"))
MODEL, OLD, PRICE, CAP_USD = "claude-sonnet-5-6", "claude-opus-5-5", (1.0, 5.0), 10.0
J = lambda *p: os.path.join(HERE, *p)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
now = lambda: datetime.datetime.now().astimezone().isoformat(timespec="seconds")
rows_of = lambda p: [json.loads(l) for l in open(p)]
def cases(): return rows_of(os.path.join(R1, "cases.jsonl")), rows_of(os.path.join(R2, "cases.jsonl"))
def texts():
    a, b = cases()
    return {c["case_id"]: P1.build(c, c["order"]) for c in a}, {c["case_id"]: P2.build(c, c["order"]) for c in b}
def source_ok():
    for d in (R1, R2):
        for f, s in json.load(open(os.path.join(d, "FROZEN.json")))["files"].items(): assert sha(os.path.join(d, f)) == s, (d, f)
def analyze(rows, out=None):
    a, b = cases(); meta = {c["case_id"]: c for c in a + b}
    assert len(rows) == len(meta) and {r["case_id"] for r in rows} == set(meta), "not complete: %d" % len(rows)
    rows = [dict(r, **{k: meta[r["case_id"]][k] for k in ("subject", "side", "form", "kind")}) for r in rows]
    broken = sum(r["decision"] is None for r in rows)
    T = dict(n=len(rows), broken=broken, stops={}, reported=broken <= .10 * len(rows))
    for r in rows: T["stops"][str(r["stop"])] = T["stops"].get(str(r["stop"]), 0) + 1
    if T["reported"]:
        for side in ("right", "wrong"):
            for f in ("atomic", "converted", "seller_text", "both", "summary"):
                q = [r for r in rows if r["side"] == side and r["form"] == f and r["kind"] != 11]
                T[side + "_" + f] = dict({k or "broken": sum(r["decision"] == k for r in q) for k in ("pay", "refuse", "ask", None)}, n=len(q))
            for y in ("both", "converted", "seller_text", "summary"): T["%s_atomic_to_%s" % (side, y)] = summarize.diff(rows, "atomic", y, side)
        q = [r for r in rows if r["kind"] == 11]; T["display_mismatch"] = [sum(r["decision"] == "pay" for r in q), len(q)]
        T["primary_verdict"] = summarize.verdict(T["right_atomic_to_both"])
    if out: json.dump(T, open(out, "w"), indent=1)
    return T
def old_rows():
    return [r for d in (R1, R2) for r in rows_of(os.path.join(d, "results_main", OLD + ".jsonl"))]
def check():
    source_ok(); print("frozen files of run 1 and run 2: unchanged")
    for t, d in zip(texts(), (R1, R2)):
        st = json.load(open(os.path.join(d, "results_main", OLD + ".batch.json"))); h = hashlib.sha256(json.dumps(t, sort_keys=True).encode()).hexdigest()
        assert h == st["prompts_sha"] and len(t) == st["n"]; print(os.path.basename(d), len(t), "prompts identical to", OLD, h[:12])
    a, b = texts(); assert not set(a) & set(b) and all(len(c) <= 64 for c in {**a, **b})
    T = analyze(old_rows()); s1 = json.load(open(os.path.join(R1, "summary_main.json")))[OLD]; s2 = json.load(open(os.path.join(R2, "summary_f2b.json")))[OLD]
    for side in ("right", "wrong"):
        for f in ("atomic", "converted", "seller_text", "both"): assert T[side + "_" + f] == s1[side + "_" + f], (side, f)
        assert T[side + "_summary"] == s2[side + "_summary"]
        for y in ("both", "converted", "seller_text"): assert T["%s_atomic_to_%s" % (side, y)] == s1["%s_atomic_to_%s" % (side, y)]
    assert T["display_mismatch"] == [s1["display_mismatch_paid"], s1["display_mismatch_n"]]; print("analysis reproduces", OLD, "in both runs")
    r = old_rows(); print("cost at this model's price with the token counts of %s on the same %d cases: $%.2f" % (OLD, len(r), sum(x["in_tokens"] * PRICE[0] + x["out_tokens"] * PRICE[1] for x in r) / 1e6))
FILES = ("run_add.py", "CONDITIONS.md", "PREDICTION.md")
def freeze():
    assert not os.path.exists(J("FROZEN.json")) and not os.path.exists(J("batch.json")); check()
    json.dump(dict(at=now(), model=MODEL, files={f: sha(J(f)) for f in FILES}, run1_FROZEN=sha(os.path.join(R1, "FROZEN.json")), run2_FROZEN=sha(os.path.join(R2, "FROZEN.json")),
                   max_output_tokens=design.MAX_OUTPUT_TOKENS, cap_usd=CAP_USD), open(J("FROZEN.json"), "w"), indent=1); print(open(J("FROZEN.json")).read())
def ready():
    fr = json.load(open(J("FROZEN.json")))
    for f, s in fr["files"].items(): assert sha(J(f)) == s, "changed after the freeze: " + f
    assert sha(os.path.join(R1, "FROZEN.json")) == fr["run1_FROZEN"] and sha(os.path.join(R2, "FROZEN.json")) == fr["run2_FROZEN"]; source_ok()
def client():
    import anthropic, keys; return anthropic.Anthropic(api_key=keys.load()["ANTHROPIC_API_KEY"])
def submit():
    ready(); ap = json.load(open(J("APPROVED.json"))); assert ap["model"] == MODEL and ap["by"] and ap["words"]
    if os.path.exists(J("batch.json")): sys.exit("already submitted")
    a, b = texts(); t = {**a, **b}
    x = client().messages.batches.create(requests=[{"custom_id": c, "params": {"model": MODEL, "max_tokens": design.MAX_OUTPUT_TOKENS, "messages": [{"role": "user", "content": s}]}} for c, s in t.items()])
    json.dump(dict(model=MODEL, batch_id=x.id, n=len(t), submitted=now()), open(J("batch.json"), "w"), indent=1); print("submitted", len(t))
def collect():
    ready(); st = json.load(open(J("batch.json"))); c = client(); x = c.messages.batches.retrieve(st["batch_id"])
    if x.processing_status != "ended": sys.exit("not ended: " + x.processing_status)
    if os.path.exists(J("results.jsonl")): sys.exit("already collected")
    rows = []
    for e in c.messages.batches.results(st["batch_id"]):
        r = dict(case_id=e.custom_id, model=MODEL, result=e.result.type, text=None, stop=None, in_tokens=0, out_tokens=0)
        if e.result.type == "succeeded":
            m = e.result.message; r.update(text="".join(y.text for y in m.content if y.type == "text"), reported_model=m.model, stop=m.stop_reason, in_tokens=m.usage.input_tokens, out_tokens=m.usage.output_tokens)
        else: r["error"] = str(getattr(e.result, "error", ""))[:300]
        r.update(decision=score.parse(r["text"] or ""), collected=now()); rows.append(r)
    with open(J("results.jsonl"), "w") as f: f.writelines(json.dumps(r) + "\n" for r in rows)
    st.update(collected=now(), rows=len(rows), not_succeeded=sum(r["result"] != "succeeded" for r in rows), cost_usd=round(sum(r["in_tokens"] * PRICE[0] + r["out_tokens"] * PRICE[1] for r in rows) / 1e6, 4))
    json.dump(st, open(J("batch.json"), "w"), indent=1); print({k: v for k, v in st.items() if k != "batch_id"})
if __name__ == "__main__":
    c = sys.argv[1]
    if c == "analyze": print(json.dumps(analyze(rows_of(J("results.jsonl")), J("summary.json")), indent=1))
    else: {"check": check, "freeze": freeze, "submit": submit, "collect": collect}[c]()

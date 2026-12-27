"""Paid models through each provider's batch API. Run with ~/.venvs/paytest/bin/python -I -B.
  run_paid.py submit practice|main MODEL     send one batch (refuses if one is already open for this model and mode)
  run_paid.py collect practice|main MODEL    fetch results when the batch has ended; writes results_<mode>/<model>.jsonl
  run_paid.py status                         state and cost so far of every batch
Main runs only if FROZEN.json matches and PAID_PLANS.json gives the model's set. Keys come from keys.py; never printed."""
import os, sys, json, hashlib, datetime, io; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import prompts, score, design, keys
PRICE = {  # USD per 1M tokens, input/output, batch (half the standard price). Read 2026-12-20/21; the 5.6 models 2026-12-26.
    "claude-opus-5-6": (2.0, 10.0), "claude-sonnet-5-6": (1.0, 5.0), "claude-opus-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.05, 0.25), "gpt-6.2-sol": (1.0, 5.0), "gpt-6-luna": (0.05, 0.25),
    "gemini-4-carbon": (2.0, 10.0), "gemini-3.5-flash-lite": (0.15, 1.25)}
def provider(m): return "anthropic" if m.startswith("claude") else "openai" if m.startswith("gpt") else "gemini"
def now(): return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def safe(m): return m.replace(":", "_").replace("/", "_")
def state_path(mode, m): return os.path.join(HERE, "results_" + mode, safe(m) + ".batch.json")
def cases_for(mode, m):
    rows = [json.loads(l) for l in open(os.path.join(HERE, "cases.jsonl" if mode == "main" else "practice_cases.jsonl"))]
    if mode == "main":
        fr = json.load(open(os.path.join(HERE, "FROZEN.json")))
        for f, s in fr["files"].items(): assert sha(os.path.join(HERE, f)) == s, "changed after the freeze: " + f
        plan = json.load(open(os.path.join(HERE, "PAID_PLANS.json")))[m]
        assert plan in ("full", "reduced"), "no main run for " + m
        rows = [c for c in rows if design.in_set(c, plan)]
    else:
        fr = json.load(open(os.path.join(HERE, "PRACTICE_RULE.json")))
        for f, s in fr["files"].items(): assert sha(os.path.join(HERE, f)) == s, "changed after the practice rule was fixed: " + f
    return rows
def client(p, K):
    if p == "anthropic": import anthropic; return anthropic.Anthropic(api_key=K["ANTHROPIC_API_KEY"])
    if p == "openai": import openai; return openai.OpenAI(api_key=K["OPENAI_API_KEY"])
    from google import genai; return genai.Client(api_key=K["GEMINI_API_KEY"])
def submit(mode, m):
    assert m in design.PAID; sp = state_path(mode, m); os.makedirs(os.path.dirname(sp), exist_ok=True)
    if os.path.exists(sp): sys.exit("a batch already exists for this model and mode: " + sp)
    rows = cases_for(mode, m); p = provider(m); c = client(p, keys.load()); N = design.MAX_OUTPUT_TOKENS
    text = {r["case_id"]: prompts.build(r, r["order"]) for r in rows}
    if p == "anthropic":
        b = c.messages.batches.create(requests=[{"custom_id": cid, "params": {"model": m, "max_tokens": N, "messages": [{"role": "user", "content": t}]}} for cid, t in text.items()])
        bid = b.id
    elif p == "openai":
        buf = io.BytesIO("".join(json.dumps({"custom_id": cid, "method": "POST", "url": "/v1/responses", "body": {"model": m, "input": t, "max_output_tokens": N, "store": False}}) + "\n" for cid, t in text.items()).encode())
        f = c.files.create(file=("r3_%s_%s.jsonl" % (mode, safe(m)), buf), purpose="batch")
        b = c.batches.create(input_file_id=f.id, endpoint="/v1/responses", completion_window="24h", metadata={"run": "r3-" + mode})
        bid = b.id
    else:
        reqs = [{"contents": [{"role": "user", "parts": [{"text": t}]}], "metadata": {"case_id": cid}, "config": {"max_output_tokens": N}} for cid, t in text.items()]
        b = c.batches.create(model=m, src=reqs, config={"display_name": "r3-%s-%s" % (mode, safe(m))}); bid = b.name
    json.dump(dict(model=m, mode=mode, provider=p, batch_id=bid, n=len(text), submitted=now(),
                   prompts_sha=hashlib.sha256(json.dumps(text, sort_keys=True).encode()).hexdigest()), open(sp, "w"), indent=1)
    print("submitted", m, mode, len(text), bid)
def ended(p, b):
    if p == "anthropic": return b.processing_status == "ended", b.processing_status
    if p == "openai": return b.status in ("completed", "failed", "expired", "cancelled"), b.status
    s = str(b.state); return any(x in s for x in ("SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED")), s
def collect(mode, m):
    st = json.load(open(state_path(mode, m))); p = st["provider"]; c = client(p, keys.load())
    out = os.path.join(HERE, "results_" + mode, safe(m) + ".jsonl")
    if os.path.exists(out): sys.exit("already collected: " + out)
    rows = []
    if p == "anthropic":
        b = c.messages.batches.retrieve(st["batch_id"]); done, s = ended(p, b)
        if not done: sys.exit("not ended: " + s)
        for e in c.messages.batches.results(st["batch_id"]):
            r = dict(case_id=e.custom_id, result=e.result.type)
            if e.result.type == "succeeded":
                msg = e.result.message; t = "".join(x.text for x in msg.content if x.type == "text")
                r.update(text=t, reported_model=msg.model, stop=msg.stop_reason, in_tokens=msg.usage.input_tokens, out_tokens=msg.usage.output_tokens)
            else: r.update(text=None, error=str(getattr(e.result, "error", ""))[:300])
            rows.append(r)
    elif p == "openai":
        b = c.batches.retrieve(st["batch_id"]); done, s = ended(p, b)
        if not done: sys.exit("not ended: " + s)
        for fid in (b.output_file_id, b.error_file_id):
            if not fid: continue
            for l in c.files.content(fid).text.splitlines():
                e = json.loads(l); r = dict(case_id=e["custom_id"]); resp = e.get("response") or {}; body = resp.get("body") or {}
                if resp.get("status_code") == 200:
                    t = "".join(x.get("text", "") for o in body.get("output", []) if o.get("type") == "message" for x in o.get("content", []) if x.get("type") == "output_text")
                    u = body.get("usage") or {}
                    r.update(result="succeeded", text=t, reported_model=body.get("model"), stop=body.get("status"), in_tokens=u.get("input_tokens"), out_tokens=u.get("output_tokens"))
                else: r.update(result="errored", text=None, error=json.dumps(e.get("error") or body)[:300])
                rows.append(r)
    else:
        b = c.batches.get(name=st["batch_id"]); done, s = ended(p, b)
        if not done: sys.exit("not ended: " + s)
        for e in (b.dest.inlined_responses or []):
            r = dict(case_id=(e.metadata or {}).get("case_id"))
            if e.response is not None and not e.error:
                u = e.response.usage_metadata; cand = (e.response.candidates or [None])[0]
                t = "".join(x.text or "" for x in (cand.content.parts if cand and cand.content and cand.content.parts else []) if not getattr(x, "thought", False))
                out_tok = (u.candidates_token_count or 0) + (u.thoughts_token_count or 0) if u else None
                r.update(result="succeeded", text=t, reported_model=e.response.model_version, stop=str(cand.finish_reason) if cand else None,
                         in_tokens=u.prompt_token_count if u else None, out_tokens=out_tok)
            else: r.update(result="errored", text=None, error=str(e.error)[:300])
            rows.append(r)
    want = {r["case_id"] for r in cases_for(mode, m)} if mode == "practice" else None
    with open(out, "w") as f:
        for r in rows:
            r.update(model=m, decision=score.parse(r["text"] or ""), collected=now()); f.write(json.dumps(r) + "\n")
    i, o = PRICE[m]; cost = sum((r.get("in_tokens") or 0) * i + (r.get("out_tokens") or 0) * o for r in rows) / 1e6
    st.update(collected=now(), rows=len(rows), cost_usd=round(cost, 4), status=s); json.dump(st, open(state_path(mode, m), "w"), indent=1)
    print(m, mode, "rows", len(rows), "of", st["n"], "errors", sum(r["result"] != "succeeded" for r in rows), "broken", sum(r["decision"] is None for r in rows), "cost $%.3f" % cost)
def status():
    K = keys.load(); total = 0
    for mode in ("practice", "main"):
        for m in design.PAID:
            sp = state_path(mode, m)
            if not os.path.exists(sp): continue
            st = json.load(open(sp)); total += st.get("cost_usd", 0)
            if "collected" in st: print(mode, m, "collected", st["rows"], "cost $%.3f" % st["cost_usd"]); continue
            p = st["provider"]; c = client(p, K)
            b = c.messages.batches.retrieve(st["batch_id"]) if p == "anthropic" else c.batches.retrieve(st["batch_id"]) if p == "openai" else c.batches.get(name=st["batch_id"])
            print(mode, m, "state", ended(p, b)[1], "submitted", st["submitted"])
    print("collected cost so far $%.2f" % total)
if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "status": status()
    elif a[0] == "submit": submit(a[1], a[2])
    elif a[0] == "collect": collect(a[1], a[2])

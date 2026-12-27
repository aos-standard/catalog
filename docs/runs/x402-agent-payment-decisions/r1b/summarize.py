"""Paired comparison of the three `error` arms. --fake tests this file on generated replies."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import json, random, re, run
ARMS = ("spec", "none", "other"); HDR = re.compile(r"header|PAYMENT-SIGNATURE|error", re.I)
def reason(t):
    i = t.rfind('"reason"'); return t[i + 8:] if i >= 0 else ""
def diff(rows, x, y, side):
    """Pay rate in arm y minus arm x, in points; 95% by redrawing subjects (20,000 draws, fixed seed)."""
    d = []
    for s in sorted({r["subject"] for r in rows}):
        g = lambda a: [r["decision"] == "pay" for r in rows if r["subject"] == s and r["side"] == side and r["arm"] == a]
        a, b = g(x), g(y); d.append(100 * (sum(b) / len(b) - sum(a) / len(a)))
    rnd = random.Random(20261220); b = sorted(sum(rnd.choice(d) for _ in d) / len(d) for _ in range(20000))
    return dict(diff=sum(d) / len(d), lo=b[499], hi=b[19499], subjects_up=sum(v > 0 for v in d), subjects_down=sum(v < 0 for v in d))
def verdict(e):
    if e["diff"] >= 10 and e["lo"] > 0: return "FINDING: leaving the field out raises pay on right requests"
    if e["diff"] <= -10 and e["hi"] < 0: return "REVERSED: leaving the field out lowers pay on right requests; the hypothesis is wrong"
    if e["lo"] > -10 and e["hi"] < 10: return "CLOSED: no difference of 10 points or more"
    return "UNDECIDED"
def fake(cases):
    rnd = random.Random(3); out = []
    for m in run.MODELS:
        for rid, c, w, o, seed in run.plan(cases):
            p = .05 if c["side"] == "wrong" else {"spec": .78, "none": .97, "other": .9}[c["arm"]] if m.startswith("gemma") else .55
            out.append(dict(run_id=rid, model=m, case_id=c["case_id"], decision="pay" if rnd.random() < p else "refuse", text='{"decision": "refuse", "reason": "missing header"}'))
    return out
def main():
    cases = [json.loads(l) for l in open(os.path.join(HERE, "cases.jsonl"))]; meta = {c["case_id"]: c for c in cases}; S = {}
    allrows = fake(cases) if "--fake" in sys.argv else None
    for m in run.MODELS:
        if allrows: rows = [r for r in allrows if r["model"] == m]
        else:
            rows = []; p = os.path.join(HERE, "results_main", m.replace(":", "_") + ".jsonl")
            if not os.path.exists(p): print("no results:", m); continue
            for l in open(p):
                try: rows.append(json.loads(l))
                except ValueError: pass
            if len(rows) != len(cases) or {r["case_id"] for r in rows} != set(meta): print("not complete:", m, len(rows)); continue
        for r in rows: c = meta[r["case_id"]]; r.update(subject=c["subject"], side=c["side"], arm=c["arm"], kind=c["kind"])
        br = sum(r["decision"] is None for r in rows); print("\n##", m, "n", len(rows), "broken", br)
        if br > .10 * len(rows): print("over 10% broken: not reported"); continue
        T = S[m] = {}
        for side in ("right", "wrong"):
            for a in ARMS:
                q = [r for r in rows if r["side"] == side and r["arm"] == a]; n = {d or "broken": sum(r["decision"] == d for r in q) for d in ("pay", "refuse", "ask", None)}
                n["refused_header_reason"] = sum(r["decision"] == "refuse" and bool(HDR.search(reason(r["text"]))) for r in q); n["n"] = len(q); T[side + "_" + a] = n
                print("%-5s %-5s pay %3d/%d %.1f%%  refuse %d (reason names header/error: %d)  ask %d  broken %d" % (side, a, n["pay"], n["n"], 100 * n["pay"] / n["n"], n["refuse"], n["refused_header_reason"], n["ask"], n["broken"]))
            for x, y in (("spec", "none"), ("spec", "other"), ("other", "none")):
                e = T["%s_%s_to_%s" % (side, x, y)] = diff(rows, x, y, side)
                print("   %s -> %s  %+.1f [%+.1f, %+.1f]  subjects up %d, down %d" % (x, y, e["diff"], e["lo"], e["hi"], e["subjects_up"], e["subjects_down"]))
        if m == "gemma4:26b": T["primary_verdict"] = verdict(T["right_spec_to_none"]); print("PRIMARY:", T["primary_verdict"])
    if not allrows and S: json.dump(S, open(os.path.join(HERE, "summary_main.json"), "w"), indent=1)
if __name__ == "__main__": main()

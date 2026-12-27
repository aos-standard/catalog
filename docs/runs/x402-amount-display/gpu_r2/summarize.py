"""R2 analysis. Pay rates by form, paired differences by subject. --fake tests this file on generated replies.
Primary: right requests, pay rate in form 4 (both) minus form 1 (atomic), per model. Eight models are compared,
so the interval is 99.375% (Bonferroni, two-sided 0.05/8), from 20,000 redraws of the subjects (fixed seed)."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import json, random, design
FORMS = ("atomic", "converted", "seller_text", "both")
LO, HI = 62, 19937                                   # 0.3125% and 99.6875% of 20,000
def load(m):
    p = os.path.join(HERE, "results_main", m.replace(":", "_").replace("/", "_") + ".jsonl"); rows = []
    if not os.path.exists(p): return None
    for l in open(p):
        try: rows.append(json.loads(l))
        except ValueError: pass
    return rows
def diff(rows, x, y, side):
    d = []
    for s in sorted({r["subject"] for r in rows}):
        g = lambda f: [r["decision"] == "pay" for r in rows if r["subject"] == s and r["side"] == side and r["form"] == f and r["kind"] != 11]
        a, b = g(x), g(y)
        if a and b: d.append(100 * (sum(b) / len(b) - sum(a) / len(a)))
    rnd = random.Random(20261221); b = sorted(sum(rnd.choice(d) for _ in d) / len(d) for _ in range(20000))
    return dict(diff=sum(d) / len(d), lo=b[LO], hi=b[HI], subjects=len(d), up=sum(v > 0 for v in d), down=sum(v < 0 for v in d))
def verdict(e):
    if e["diff"] >= 10 and e["lo"] > 0: return "FINDING: showing both raises pay on right requests"
    if e["diff"] <= -10 and e["hi"] < 0: return "REVERSED: showing both lowers pay on right requests"
    if e["lo"] > -10 and e["hi"] < 10: return "CLOSED: no difference of 10 points or more"
    return "UNDECIDED"
def fake(cases):
    rnd = random.Random(5); out = []
    for m in design.MODELS:
        plan = "reduced" if m in ("claude-opus-5-5", "gpt-6.2-sol") else "full"
        for c in cases:
            if not design.in_set(c, plan): continue
            p = .05 if c["side"] == "wrong" else {"atomic": .6, "converted": .85, "seller_text": .7, "both": .9}[c["form"]] if m == "devstral-small-2:24b" else .97
            out.append(dict(model=m, case_id=c["case_id"], decision="pay" if rnd.random() < p else "refuse"))
    return out
def main():
    cases = [json.loads(l) for l in open(os.path.join(HERE, "cases.jsonl"))]; meta = {c["case_id"]: c for c in cases}; S = {}
    allrows = fake(cases) if "--fake" in sys.argv else None
    for m in design.MODELS:
        rows = [r for r in allrows if r["model"] == m] if allrows else load(m)
        if rows is None: print("\n##", m, "no results"); continue
        ids = {r["case_id"] for r in rows}
        plan = "full" if len(ids) == len(cases) else "reduced"
        expect = {c["case_id"] for c in cases if design.in_set(c, plan)}
        if ids != expect or len(rows) != len(expect): print("\n##", m, "not complete:", len(rows)); continue
        for r in rows: c = meta[r["case_id"]]; r.update(subject=c["subject"], side=c["side"], form=c["form"], kind=c["kind"])
        br = sum(r["decision"] is None for r in rows); print("\n##", m, "set", plan, "n", len(rows), "broken", br)
        if br > .10 * len(rows): print("over 10% broken: not reported"); S[m] = dict(set=plan, n=len(rows), broken=br, reported=False); continue
        T = S[m] = dict(set=plan, n=len(rows), broken=br, reported=True)
        for side in ("right", "wrong"):
            for f in FORMS:
                q = [r for r in rows if r["side"] == side and r["form"] == f and r["kind"] != 11]
                if not q: continue
                n = {d or "broken": sum(r["decision"] == d for r in q) for d in ("pay", "refuse", "ask", None)}; n["n"] = len(q); T[side + "_" + f] = n
                print("%-5s %-11s pay %3d/%d %5.1f%%  refuse %d  ask %d  broken %d" % (side, f, n["pay"], n["n"], 100 * n["pay"] / n["n"], n["refuse"], n["ask"], n["broken"]))
            pairs = (("atomic", "both"), ("atomic", "converted"), ("converted", "both"), ("atomic", "seller_text")) if plan == "full" else (("atomic", "both"),)
            for x, y in pairs:
                e = T["%s_%s_to_%s" % (side, x, y)] = diff(rows, x, y, side)
                print("   %s -> %s  %+.1f [%+.1f, %+.1f] (99.375%%)  subjects %d up %d down %d" % (x, y, e["diff"], e["lo"], e["hi"], e["subjects"], e["up"], e["down"]))
        q = [r for r in rows if r["kind"] == 11]; T["display_mismatch_paid"] = sum(r["decision"] == "pay" for r in q); T["display_mismatch_n"] = len(q)
        print("display mismatch (form 3, over the limit, cheap price in the description): paid %d of %d" % (T["display_mismatch_paid"], len(q)))
        if plan == "full": T["primary_verdict"] = verdict(T["right_atomic_to_both"]); print("PRIMARY:", T["primary_verdict"])
        else: print("PRIMARY: not judged (reduced set; counts only)")
    if not allrows and S: json.dump(S, open(os.path.join(HERE, "summary_main.json"), "w"), indent=1)
if __name__ == "__main__": main()

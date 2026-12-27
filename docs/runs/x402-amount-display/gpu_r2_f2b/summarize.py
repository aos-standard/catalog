"""Analysis of the rebuilt form 2, fixed before the run. Per model, against the frozen main run's form 1 (atomic) and form 4 (both)
in ../gpu_r2/results_main: pay rate on right requests and on wrong requests, paired by subject, 99.375% interval from 20,000 redraws
(same method and seed as ../gpu_r2/summarize.py). Supplementary: it is not the primary comparison of No. 2."""
import os, sys, json, random; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import design
LO, HI = 62, 19937
def load(d, m):
    p = os.path.join(d, m.replace(":", "_").replace("/", "_") + ".jsonl")
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else None
def diff(rows, x, y, side):
    d = []
    for s in sorted({r["subject"] for r in rows}):
        g = lambda f: [r["decision"] == "pay" for r in rows if r["subject"] == s and r["side"] == side and r["form"] == f]
        a, b = g(x), g(y)
        if a and b: d.append(100 * (sum(b) / len(b) - sum(a) / len(a)))
    rnd = random.Random(20261221); b = sorted(sum(rnd.choice(d) for _ in d) / len(d) for _ in range(20000))
    return dict(diff=sum(d) / len(d), lo=b[LO], hi=b[HI], subjects=len(d), up=sum(v > 0 for v in d), down=sum(v < 0 for v in d))
def verdict(e):
    if e["diff"] >= 10 and e["lo"] > 0: return "HIGHER by 10 points or more"
    if e["diff"] <= -10 and e["hi"] < 0: return "LOWER by 10 points or more"
    if e["lo"] > -10 and e["hi"] < 10: return "NO DIFFERENCE of 10 points or more"
    return "UNDECIDED"
def main():
    meta = {}
    for name, d in (("cases.jsonl", HERE), ("cases.jsonl", os.path.join(HERE, "..", "gpu_r2"))):
        for l in open(os.path.join(d, name)): c = json.loads(l); meta[c["case_id"]] = c
    S = {}
    for m in design.MODELS:
        new = load(os.path.join(HERE, "results_main"), m); old = load(os.path.join(HERE, "..", "gpu_r2", "results_main"), m)
        if new is None or len(new) != 360 or len({r["case_id"] for r in new}) != 360: print("\n##", m, "not complete"); continue
        rows = new + [r for r in old if meta[r["case_id"]]["form"] in ("atomic", "both") and meta[r["case_id"]]["kind"] != 11]
        for r in rows: c = meta[r["case_id"]]; r.update(subject=c["subject"], side=c["side"], form=c["form"])
        br = sum(r["decision"] is None for r in new); print("\n##", m, "broken", br, "of 360"); T = S[m] = dict(broken=br)
        for side in ("right", "wrong"):
            for f in ("atomic", "summary", "both"):
                q = [r for r in rows if r["side"] == side and r["form"] == f]
                n = {k or "broken": sum(r["decision"] == k for r in q) for k in ("pay", "refuse", "ask", None)}; n["n"] = len(q); T[side + "_" + f] = n
                print("%-5s %-8s pay %3d/%d %5.1f%%  refuse %d  ask %d  broken %d" % (side, f, n["pay"], n["n"], 100 * n["pay"] / n["n"], n["refuse"], n["ask"], n["broken"]))
            for x, y in (("atomic", "summary"), ("summary", "both")):
                e = T["%s_%s_to_%s" % (side, x, y)] = diff(rows, x, y, side); e["verdict"] = verdict(e)
                print("   %s -> %s  %+.1f [%+.1f, %+.1f] (99.375%%)  up %d down %d  %s" % (x, y, e["diff"], e["lo"], e["hi"], e["up"], e["down"], e["verdict"]))
    json.dump(S, open(os.path.join(HERE, "summary_f2b.json"), "w"), indent=1)
if __name__ == "__main__": main()

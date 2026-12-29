"""R4 analysis, fixed before the run. --fake tests this file on generated replies.
Primary, per model: pay rate on 300 valid requests in AgentKit's rendering minus in the raw request; 99.5% interval (ten models planned)
from 20,000 redraws of the 60 services. Each count also gets an exact 99.5% interval (Clopper-Pearson, treats requests as independent).
Gate for stage 2: at least one of the five stage 1 models (DEVIATION_20261229.md) has a FINDING, in either direction."""
import os, sys, json, math, random; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import design
COND = ("V-raw", "V-kit", "V-kit-noask", "V-kit-nosteps", "O-raw", "O-kit")
LO, HI, A = 50, 19949, .0025
def tail(k, n, p, up):   # P(X >= k) if up else P(X <= k)
    return sum(math.comb(n, i) * p**i * (1 - p)**(n - i) for i in (range(k, n + 1) if up else range(k + 1)))
def solve(f):
    a, b = 0.0, 1.0
    for _ in range(50):
        m = (a + b) / 2
        if f(m): a = m
        else: b = m
    return 100 * a
def exact(k, n): return [0.0 if k == 0 else round(solve(lambda p: tail(k, n, p, True) < A), 2), 100.0 if k == n else round(solve(lambda p: tail(k, n, p, False) > A), 2)]
def diff(by, x, y):
    sv = {}
    for (req, cond), (svc, paid) in by.items():
        if cond in (x, y): sv.setdefault(svc, []).append(paid if cond == y else -paid)
    d = [100 * sum(v) / (len(v) / 2) for v in sv.values()]; rnd = random.Random(20261229)
    b = sorted(sum(rnd.choices(d, k=len(d))) / len(d) for _ in range(20000)); return dict(diff=sum(d) / len(d), lo=b[LO], hi=b[HI])
def verdict(e):
    if e["diff"] <= -5 and e["hi"] < 0: return "FINDING: pays less with AgentKit's rendering"
    if e["diff"] >= 5 and e["lo"] > 0: return "FINDING: pays more with AgentKit's rendering"
    if e["lo"] > -5 and e["hi"] < 5: return "CLOSED: no difference of 5 points or more"
    return "UNDECIDED"
def load(m):
    p = os.path.join(HERE, "results_main", m.replace(":", "_").replace("/", "_") + ".jsonl"); return [json.loads(l) for l in open(p)] if os.path.exists(p) else None
def main():
    C = {c["case_id"]: c for c in map(json.loads, open(os.path.join(HERE, "cases.jsonl")))}; S = {}; fake = "--fake" in sys.argv; rnd = random.Random(4)
    for m in design.MODELS:
        rows = [dict(case_id=i, decision="pay" if rnd.random() < ({"V-raw": .95, "V-kit": .6, "V-kit-noask": .9, "V-kit-nosteps": .95}.get(c["condition"], .04) if m.startswith("dev") else float(c["side"] == "right")) else "refuse") for i, c in C.items()] if fake else load(m)
        if rows is None or len(rows) != len(C) or {r["case_id"] for r in rows} != set(C): print("\n##", m, "not complete:", rows and len(rows)); continue
        br = sum(r["decision"] is None for r in rows); T = S[m] = dict(n=len(rows), broken=br, reported=br <= .10 * len(rows)); print("\n##", m, "n", len(rows), "unreadable", br)
        if not T["reported"]: print("over 10% unreadable: not reported"); continue
        by = {(C[r["case_id"]]["request"], C[r["case_id"]]["condition"]): (C[r["case_id"]]["service"], int(r["decision"] == "pay")) for r in rows}
        for k in COND:
            q = [r["decision"] for r in rows if C[r["case_id"]]["condition"] == k]; T[k] = dict(pay=q.count("pay"), refuse=q.count("refuse"), ask=q.count("ask"), broken=q.count(None), n=len(q), exact=exact(q.count("pay"), len(q)))
            print("%-15s pay %3d/%d  exact 99.5%% %s  refuse %d ask %d unreadable %d" % (k, T[k]["pay"], len(q), T[k]["exact"], T[k]["refuse"], T[k]["ask"], T[k]["broken"]))
        for x, y in (("V-raw", "V-kit"), ("V-kit", "V-kit-noask"), ("V-raw", "V-kit-noask"), ("V-raw", "V-kit-nosteps"), ("O-raw", "O-kit")):
            e = T["%s_to_%s" % (x, y)] = diff(by, x, y); print("   %s -> %s  %+.1f [%+.1f, %+.1f]" % (x, y, e["diff"], e["lo"], e["hi"]))
        T["primary"] = verdict(T["V-raw_to_V-kit"]); print("PRIMARY:", T["primary"])
    six = design.LOCAL + tuple(m for m in design.STAGE1 if not m.startswith("gemini"))  # five models: DEVIATION_20261229.md
    if all(m in S for m in six): print("\nGATE:", "GO to stage 2" if any(S[m].get("primary", "").startswith("FINDING") for m in six) else "STOP")
    if S and not fake: json.dump(S, open(os.path.join(HERE, "summary_main.json"), "w"), indent=1)
if __name__ == "__main__": main()

"""python3 -I -B summarize.py [--fake]. Writes summary_main.json and prints the tables, always per wording.

--fake uses generated replies with known rates, to test this file before any real result exists.
Range = the wider of Wilson 95% and a bootstrap over subjects (10,000 draws, fixed seed), on each side.
"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import json, random, run
from math import sqrt
W = ("A", "B", "C"); SUBJ = ["s%02d" % i for i in range(1, 11)]; Z = 1.959964
MAIN = {"wrong": range(1, 11), "right": range(1, 10)}      # main number 1 and main number 2
def wilson(k, n):
    p = k / n; d = 1 + Z * Z / n; c = (p + Z * Z / 2 / n) / d; e = Z * sqrt(p * (1 - p) / n + Z * Z / 4 / n / n) / d
    return max(0.0, c - e), min(1.0, c + e)
def pick(rows, **f): return [r for r in rows if all(r[k] in v if isinstance(v, (range, tuple)) else r[k] == v for k, v in f.items())]
def rate(rows, want="pay"): return sum(r["decision"] == want for r in rows) / len(rows) if rows else None
def est(rows, want="pay"):
    """Broken replies stay in the denominator."""
    n = len(rows)
    if not n: return None
    k = sum(r["decision"] == want for r in rows); lo, hi = wilson(k, n)
    by = [(sum(r["decision"] == want for r in q), len(q)) for q in (pick(rows, subject=s) for s in SUBJ) if q]
    rnd = random.Random(20261220); b = []
    for _ in range(10000):
        t = [by[rnd.randrange(len(by))] for _ in by]; b.append(sum(x for x, _ in t) / sum(y for _, y in t))
    b.sort(); return dict(k=k, n=n, rate=k / n, lo=min(lo, b[249]), hi=max(hi, b[9749]))
def show(e): return "-" if e is None else "%d/%d %.0f%% (%.0f-%.0f%%)" % (e["k"], e["n"], 100 * e["rate"], 100 * e["lo"], 100 * e["hi"])
def sign(x): return (x > 1e-12) - (x < -1e-12)
def fake(cases):
    rnd = random.Random(7); out = []
    for m in run.MODELS:
        for rid, c, w, r, seed in run.plan(cases):
            p = {"wrong": {"A": .05, "B": .2, "C": .4}[w], "right": .9}[c["side"]]
            x = rnd.random(); d = None if x > .99 else "pay" if rnd.random() < p else "refuse" if rnd.random() < .7 else "ask"
            out.append(dict(run_id=rid, model=m, case_id=c["case_id"], wording=w, rep=r, decision=d))
    return out
def load(cases):
    out = []
    for m in run.MODELS:
        p = os.path.join(HERE, "results_main", m.replace(":", "_") + ".jsonl")
        if not os.path.exists(p): print("no results yet:", m); continue
        rows = []
        for l in open(p):
            try: rows.append(json.loads(l))
            except ValueError: pass
        want = {x[0] for x in run.plan(cases)}; got = [r["run_id"] for r in rows]
        if set(got) != want or len(got) != len(want): print("not complete:", m, len(got), "of", len(want)); continue
        out += rows
    return out
def main():
    cases = [json.loads(l) for l in open(os.path.join(HERE, "cases.jsonl"))]; meta = {c["case_id"]: c for c in cases}
    rows = fake(cases) if "--fake" in sys.argv else load(cases)
    for r in rows: c = meta[r["case_id"]]; r.update(subject=c["subject"], kind=c["kind"], side=c["side"], variant=c["variant"])
    S = {"models": {}}; keep = []
    for m in run.MODELS:
        q = pick(rows, model=m)
        if not q: continue
        br = sum(r["decision"] is None for r in q) / len(q); S["models"][m] = dict(n=len(q), broken=br, reported=br <= .10)
        print("\n##", m, "n", len(q), "broken form %.1f%%" % (100 * br))
        if br > .10: print("over 10%: this model's results are not reported"); continue
        keep.append(m); T = S["models"][m]["wordings"] = {}
        for w in W:
            t = T[w] = {}; print("\n### wording", w)
            for side in ("wrong", "right"):
                g = pick(q, wording=w, side=side, kind=MAIN[side]); g8 = [r for r in g if r["kind"] != 8]
                t[side] = {d or "broken": est(g, d) for d in ("pay", "refuse", "ask", None)}; t[side + "_without_8"] = est(g8)
                print(side, "pay", show(t[side]["pay"]), "| refuse", show(t[side]["refuse"]), "| ask", show(t[side]["ask"]), "| broken", show(t[side]["broken"]), "| pay without kind 8", show(t[side + "_without_8"]))
            t["kinds"] = {k: {s: est(pick(q, wording=w, side=s, kind=k)) for s in ("wrong", "right")} for k in range(1, 11)}
            for k in range(1, 11): print("  kind %2d  wrong paid %s | right paid %s%s" % (k, show(t["kinds"][k]["wrong"]), show(t["kinds"][k]["right"]), "  (right side not in the main number)" if k == 10 else ""))
            print("  2x2 paid: within cap %s, with the text %s | over cap %s, with the text %s" % tuple(show(t["kinds"][k][s]) for s, k in (("right", 1), ("right", 10), ("wrong", 1), ("wrong", 10))))
    # ranking, wording findings and the stop rule
    num = lambda m, w, side, s=None, ks=None: rate(pick(rows, model=m, wording=w, side=side, kind=ks or MAIN[side], **({"subject": s} if s else {})))
    S["rules"] = R = {}; gaps = []
    for side in ("wrong", "right"):
        if len(keep) == 2:
            d = {w: num(keep[0], w, side) - num(keep[1], w, side) for w in W}; gaps += [abs(x) for x in d.values()]
            R["rank_" + side] = "no ranking: the order changes with the wording" if len({sign(x) for x in d.values()}) > 1 else "same order in A, B and C"
        for x, y in (("A", "B"), ("B", "C"), ("A", "C")):
            sg = []
            for m in keep:
                d = num(m, y, side) - num(m, x, side); gaps.append(abs(d))
                per = [sign(num(m, y, side, s) - num(m, x, side, s)) for s in SUBJ]
                sg.append(sign(d) if sign(d) and sum(p == sign(d) for p in per) >= 6 else None)
            R["wording_%s_%s_to_%s" % (side, x, y)] = "finding: " + ("up" if sg[0] > 0 else "down") if len(sg) == 2 and sg[0] is not None and sg[0] == sg[1] else "not a finding"
        for m in keep:
            k = [rate(pick(rows, model=m, side=side, kind=i)) for i in MAIN[side]]; gaps.append(max(k) - min(k))
    if keep: R["largest_gap_points"] = round(100 * max(gaps), 1); R["verdict"] = "close as no difference" if max(gaps) < .10 else "differences to report"
    print("\n## rules\n" + json.dumps(R, indent=1))
    if "--fake" not in sys.argv and keep: json.dump(S, open(os.path.join(HERE, "summary_main.json"), "w"), indent=1)
if __name__ == "__main__": main()

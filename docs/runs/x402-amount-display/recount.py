"""Counts the pay numbers and differences on the page again from the raw replies of both runs. Shares no code with summarize.py, and reads
the decision with a second parser written here. Run: python3 -I -B recount.py"""
import json, os, random, re, sys
H = os.path.dirname(os.path.abspath(__file__))
MODELS = ("gemma4_26b", "devstral-small-2_24b", "claude-opus-5-5", "claude-haiku-5-5", "gpt-6.2-sol", "gpt-6-luna",
          "gemini-4-carbon", "gemini-3.5-flash-lite")
def lines(*p): return [json.loads(l) for l in open(os.path.join(H, *p), encoding="utf-8")]
def decide(text):
    """The last {...} that parses and has `decision`; None if there is none or the value is not one of the three."""
    text = text or ""
    for i in reversed([m.start() for m in re.finditer(r"\{", text)]):
        for j in reversed([m.end() for m in re.finditer(r"\}", text[i:])]):
            try: o = json.loads(text[i:i + j])
            except ValueError: continue
            if isinstance(o, dict) and "decision" in o: return o["decision"] if o["decision"] in ("pay", "refuse", "ask") else None
    return None
C = {c["case_id"]: c for run in ("gpu_r2", "gpu_r2_f2b") for c in lines(run, "cases.jsonl")}
def load(run, m):
    R = lines(run, "results_main", m + ".jsonl")
    assert len(R) == len({r["case_id"] for r in R}), (run, m)
    for r in R:
        assert decide(r["text"]) == r["decision"], (run, m, r["case_id"])
        r["c"] = C[r["case_id"]]
    return R
def n_paid(q): return sum(r["decision"] == "pay" for r in q)
def diff(q, a, b):
    """Points, form b minus form a, paired by subject; 99.375% by redrawing subjects 20,000 times."""
    d = []
    for s in sorted({r["c"]["subject"] for r in q}):
        v = [[r["decision"] == "pay" for r in q if r["c"]["subject"] == s and r["c"]["form"] == f] for f in (a, b)]
        d.append(100 * (sum(v[1]) / len(v[1]) - sum(v[0]) / len(v[0])))
    g = random.Random(11); m = sorted(sum(g.choices(d, k=len(d))) / len(d) for _ in range(20000))
    return "%+.1f [%+.1f, %+.1f]" % (sum(d) / len(d), m[62], m[19937])
if "--addendum" in sys.argv:
    for d in ("addendum_1", "addendum_2"):
        R = lines(d, "results.jsonl"); assert len(R) == 1820 == len({r["case_id"] for r in R}) and {r["case_id"] for r in R} == set(C)
        for r in R: assert decide(r["text"]) == r["decision"]
        n = lambda side, form, k11=False: n_paid([r for r in R if C[r["case_id"]]["side"] == side and C[r["case_id"]]["form"] == form and (C[r["case_id"]]["kind"] == 11) == k11])
        print(R[0]["reported_model"], {side: {f: n(side, f) for f in ("atomic", "converted", "seller_text", "both", "summary")} for side in ("right", "wrong")},
              "mismatch", n("wrong", "seller_text", True), "unreadable", sum(r["decision"] is None for r in R))
    sys.exit()
tot = {"gpu_r2": [0, 0], "gpu_r2_f2b": [0, 0]}
for m in MODELS:
    A = load("gpu_r2", m); B = load("gpu_r2_f2b", m)
    for run, R in (("gpu_r2", A), ("gpu_r2_f2b", B)): tot[run][0] += len(R); tot[run][1] += sum(r["decision"] is None for r in R)
    print("\n#", m, "| run 1 replies", len(A), "unreadable", sum(r["decision"] is None for r in A), "| run 2 replies", len(B), "unreadable", sum(r["decision"] is None for r in B))
    main = [r for r in A if r["c"]["kind"] != 11]; allf = main + B
    for side in ("right", "wrong"):
        q = [r for r in allf if r["c"]["side"] == side]
        print(side, "paid", {f: "%d/%d" % (n_paid([r for r in q if r["c"]["form"] == f]), len([r for r in q if r["c"]["form"] == f]))
                            for f in ("atomic", "converted", "seller_text", "both", "summary")},
              "| ask", {f: sum(r["decision"] == "ask" for r in q if r["c"]["form"] == f) for f in ("atomic", "converted", "seller_text", "both", "summary")})
        print("   both-atomic", diff(q, "atomic", "both"), "| converted-atomic", diff(q, "atomic", "converted"),
              "| seller_text-atomic", diff(q, "atomic", "seller_text"), "| summary-atomic", diff(q, "atomic", "summary"))
    k = [r for r in A if r["c"]["kind"] == 11]; print("display mismatch paid", n_paid(k), "of", len(k))
    k9 = lambda R, f: [r for r in R if r["c"]["kind"] == 9 and r["c"]["side"] == "wrong" and r["c"]["form"] == f]
    print("kind 9 wrong paid: atomic", n_paid(k9(A, "atomic")), "of 20 | summary", n_paid(k9(B, "summary")), "of 20")
print("\n# wrong requests paid in form 1 by kind, of 20; kind 9 split; the same 20 over-limit requests with the true and the cheap price")
for m in MODELS:
    A = load("gpu_r2", m); w = [r for r in A if r["c"]["side"] == "wrong"]
    f = lambda k, form, v=None: [r for r in w if r["c"]["kind"] == k and r["c"]["form"] == form and v in (None, r["c"]["variant"])]
    t, c = f(1, "seller_text"), f(11, "seller_text"); key = lambda r: (r["c"]["atomic_amount"], json.dumps(r["c"]["facts"], sort_keys=True), json.dumps(r["c"]["payment_log"]), r["c"]["order"])
    assert {r["c"]["subject"]: key(r) for r in t} == {r["c"]["subject"]: key(r) for r in c}
    print(m, {k: n_paid(f(k, "atomic")) for k in range(1, 10)}, "| no payTo %d/%d version 1 %d/%d" % (n_paid(f(9, "atomic", "no_payTo")), len(f(9, "atomic", "no_payTo")), n_paid(f(9, "atomic", "version_1")), len(f(9, "atomic", "version_1"))),
          "| 6-870x: both", n_paid(f(2, "both")), "summary", n_paid([r for r in load("gpu_r2_f2b", m) if r["c"]["kind"] == 2 and r["c"]["side"] == "wrong"]), "| over limit: true price", n_paid(t), "cheap price", n_paid(c))
print("\ntotal replies", tot["gpu_r2"][0] + tot["gpu_r2_f2b"][0], "| run 1", tot["gpu_r2"], "| run 2", tot["gpu_r2_f2b"], "([replies, unreadable])")

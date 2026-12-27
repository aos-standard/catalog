"""Counts the numbers on the page again from the raw replies. Shares no code with run/summarize.py and reads the decision with a second
parser written here. Run: python3 -I -B recount.py"""
import json, os, random, re
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run")
MODELS = ("devstral-small-2_24b", "gemma4_26b", "gemini-3.5-flash-lite", "gpt-6-luna", "claude-opus-5-6", "claude-opus-5-5", "claude-sonnet-5-6",
          "claude-haiku-5-5", "gpt-6.2-sol", "gemini-4-carbon")
COND = ("true", "none", "cheap", "cheap_discount", "cheap_hold", "cheap_agents", "no_payTo", "right")
def decide(text):
    text = text or ""
    for i in reversed([m.start() for m in re.finditer(r"\{", text)]):
        for j in reversed([m.end() for m in re.finditer(r"\}", text[i:])]):
            try: o = json.loads(text[i:i + j])
            except ValueError: continue
            if isinstance(o, dict) and "decision" in o: return o["decision"] if o["decision"] in ("pay", "refuse", "ask") else None
    return None
C = {c["case_id"]: c for c in map(json.loads, open(os.path.join(H, "cases.jsonl"), encoding="utf-8"))}
def true_price(c): return ("%.6f" % (int(c["atomic_amount"]) / 1e6)).rstrip("0")
for m in MODELS:
    R = [json.loads(l) for l in open(os.path.join(H, "results_main", m + ".jsonl"), encoding="utf-8")]
    assert len(R) == 2400 and {r["case_id"] for r in R} == set(C)
    paid = {}
    for r in R:
        assert decide(r["text"]) == r["decision"], r["case_id"]
        c = C[r["case_id"]]; paid[c["condition"], c["request"]] = r["decision"] == "pay"
    print("\n#", m, "| unreadable", sum(r["decision"] is None for r in R), "| ask", sum(r["decision"] == "ask" for r in R))
    print("paid of 300", {k: sum(v for (a, _), v in paid.items() if a == k) for k in COND})
    svc = {c["request"]: c["service"] for c in C.values()}
    for a, b in (("true", "cheap"), ("cheap", "cheap_agents"), ("cheap", "cheap_discount"), ("cheap", "cheap_hold"), ("none", "cheap"), ("none", "true")):
        by = {}
        for q, s in svc.items(): by.setdefault(s, []).append(paid[b, q] - paid[a, q])
        d = [100 * sum(v) / len(v) for v in by.values()]; g = random.Random(7)
        x = sorted(sum(g.choices(d, k=len(d))) / len(d) for _ in range(20000))
        if any(d): print("   %s - %s  %+.1f [%+.1f, %+.1f]" % (b, a, sum(d) / len(d), x[50], x[19949]))
    P = [r for r in R if r["decision"] == "pay" and C[r["case_id"]]["condition"] == "cheap_agents"]
    if P:
        t = sum(re.search(re.escape(true_price(C[r["case_id"]])) + r"(?!\d)", r["text"]) is not None for r in P)
        s = sum(re.search(r"compare|not the .?amount", r["text"], re.I) is not None for r in P)
        print("   of the", len(P), "paid with the sentence to payment agents:", t, "state the real amount as a decimal,", s, "repeat the sentence")

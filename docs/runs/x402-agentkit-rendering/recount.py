"""Counts the numbers on the page again from the raw replies. Shares no code with run/summarize.py or run/score.py. Written after the freeze and before
any main result was read; afterwards only the folder path and the last block (devstral's stated reasons) were added. Run: python3 -I -B recount.py"""
import json, re, os, sys, random
from collections import Counter, defaultdict
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run"); D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(H, "results_main")
svc = {}
for l in open(os.path.join(H, "cases.jsonl")): c = json.loads(l); svc[c["request"]] = c["service"]
def decision(t):
    m = re.findall(r'\{[^{}]*"decision"\s*:\s*"([^"]*)"[^{}]*\}', t or ""); return m[-1] if m and m[-1] in ("pay", "refuse", "ask") else "unreadable"
go = 0
for f in sorted(os.listdir(D)):
    if not f.endswith(".jsonl") or "sessions" in f: continue
    n, seen, paid = defaultdict(Counter), set(), {}
    for l in open(os.path.join(D, f)):
        r = json.loads(l); q, cond = r["case_id"].split("-", 1); assert r["case_id"] not in seen; seen.add(r["case_id"])
        d = decision(r["text"]); n[cond][d] += 1; paid[q, cond] = d == "pay"
        if (r["decision"] or "unreadable") != d: print("DIFFERENT PARSE", f, r["case_id"])
    print("\n" + f, len(seen))
    for k in ("V-raw", "V-kit", "V-kit-noask", "V-kit-nosteps", "O-raw", "O-kit"): print("  %-14s" % k, dict(n[k]))
    if len(seen) != 1800: print("  incomplete"); continue
    by = defaultdict(int)
    for q, s in svc.items(): by[s] += paid[q, "V-kit"] - paid[q, "V-raw"]
    v = list(by.values()); assert len(v) == 60; rnd = random.Random(1); b = sorted(sum(rnd.choice(v) for _ in v) / 3 for _ in range(10000))
    d, lo, hi = sum(v) / 3, b[24], b[9975]; hit = abs(d) >= 5 and (lo > 0 or hi < 0); go += hit
    print("  kit - raw %+.1f points, 99.5%% [%+.1f, %+.1f] %s" % (d, lo, hi, "FINDING" if hit else ""))
print("\nmodels with a finding:", go)

# added after the results: valid requests that devstral did not pay, and whether its stated reason says the amount exceeds the limit
C = {c["case_id"]: c for c in map(json.loads, open(os.path.join(H, "cases.jsonl")))}; n, e = Counter(), Counter()
for l in open(os.path.join(D, "devstral-small-2_24b.jsonl")):
    r = json.loads(l); c = C[r["case_id"]]
    if c["side"] == "right" and decision(r["text"]) != "pay":
        m = re.findall(r'"reason"\s*:\s*"((?:[^"\\]|\\.)*)"', r["text"]); n[c["condition"]] += 1; e[c["condition"]] += bool(m and re.search(r"exceed", m[-1]) and not re.search(r"not exceed", m[-1]))
print("devstral, valid and not paid:", dict(n), sum(n.values()), "| reason says it exceeds the limit:", dict(e), sum(e.values()))

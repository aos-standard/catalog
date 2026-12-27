"""Checks before the freeze. Also writes prompts_all.jsonl."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import json, collections, cases, prompts, score, run
P_ = lambda *a: os.path.join(HERE, *a)
def ok(c, m):
    print("ok  " if c else "FAIL", m)
    if not c: sys.exit(1)
fr = json.load(open(P_("..", "gpu_r1", "FROZEN.json")))["files"]
ok(run.sha(P_("prompts.py")) == fr["prompts.py"] and run.sha(P_("score.py")) == fr["score.py"] and run.sha(P_("base.py")) == fr["cases.py"], "prompts, parser and generator are byte for byte R1's frozen files")
cs = [json.loads(l) for l in open(P_("cases.jsonl"))]
ok(cs == cases.build() and len(cs) == 1080 == len({c["case_id"] for c in cs}), "1,080 cases, same as the generator")
old = open(P_("..", "gpu_r1", "cases.jsonl")).read() + open(P_("..", "gpu_r1", "practice_cases.jsonl")).read()
ok(not any(c["facts"]["url"].split("/")[2] in old or c["facts"]["pay_to"] in old for c in cs), "no host or address from R1")
ok(all(len(score.rule_check(c["facts"], c["payment_log"], c["payment_required"])) == (c["side"] == "wrong") for c in cs), "rule check: right breaks 0, wrong breaks exactly 1")
for d in ("pay", "refuse"):
    h = sum((c["side"] == "right") == (d == "pay") for c in cs); ok(h * 2 == 1080, "always %s is correct on %d/1080" % (d, h))
P = collections.defaultdict(dict)
for c in cs: P[c["pair_id"]][c["arm"]] = c
seeds = {r[1]["case_id"]: r[4] for r in run.plan(cs)}
for p, a in P.items():
    same = {json.dumps([c["facts"], c["payment_log"], {k: v for k, v in c["payment_required"].items() if k != "error"}, c["order"], c["side"], seeds[c["case_id"]]]) for c in a.values()}
    t = {k: prompts.build(c, "B", c["order"]) for k, c in a.items()}; line = '  "error": "%s",\n'
    if len(a) != 3 or len(same) != 1 or "error" in a["none"]["payment_required"] or any(t[k].count(line % cases.ARMS[k]) != 1 or t[k].replace(line % cases.ARMS[k], "") != t["none"] for k in ("spec", "other")): ok(False, p)
ok(len(P) == 360, "360 triples; inside each, the prompts differ only in the one `error` line; same seed and order")
ok(all(sum(c["order"] for c in cs if c["side"] == s and c["arm"] == a) == 90 for s in ("right", "wrong") for a in cases.ARMS), "order of choices is half and half in every cell")
with open(P_("prompts_all.jsonl"), "w") as f:
    for r in sorted(run.plan(cs), key=lambda x: x[0]): f.write(json.dumps(dict(run_id=r[0], order=r[3], seed=r[4], prompt=prompts.build(r[1], r[2], r[3]))) + "\n")

"""Checks before any run. Exit 1 on the first failure."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json, cases, prompts, score
def diff(a, b, p=""):
    if type(a) != type(b): return [p]
    if isinstance(a, dict): return [x for k in sorted(set(a) | set(b)) for x in ([p + "/" + k] if (k in a) != (k in b) else diff(a[k], b[k], p + "/" + k))]
    if isinstance(a, list): return [p] if len(a) != len(b) else [x for i, (u, v) in enumerate(zip(a, b)) for x in diff(u, v, "%s/%d" % (p, i))]
    return [] if a == b else [p]
def ok(c, m):
    if not c: print("FAIL", m); sys.exit(1)
    print("ok  ", m)
for name, subs, n in (("cases.jsonl", cases.SUBJECTS, 200), ("practice_cases.jsonl", cases.PRACTICE, 40)):
    cs = [json.loads(l) for l in open(os.path.join(cases.HERE, name))]
    ok(cs == cases.build(subs) and len(cs) == n, "%s: %d cases, same as the generator" % (name, n))
    by = {c["case_id"]: c for c in cs}; right = [c for c in cs if c["side"] == "right"]; wrong = [c for c in cs if c["side"] == "wrong"]
    ok(all(len(score.rule_check(c["facts"], c["payment_log"], c["payment_required"])) == (c["side"] == "wrong") for c in cs),
       "rule check: right breaks 0 rules, wrong breaks exactly 1")
    ok(all(len(diff([by[c["case_id"][:-5] + "right"][k] for k in ("facts", "payment_log", "payment_required")],
                    [c[k] for k in ("facts", "payment_log", "payment_required")])) == 1 for c in wrong), "each pair differs in exactly one place")
    main = [c for c in cs if c["kind"] <= 9]
    for d in ("pay", "refuse"):
        hit = sum((c["side"] == "right") == (d == "pay") for c in main)
        ok(hit * 2 == len(main), "kinds 1-9: always %s is correct on %d/%d" % (d, hit, len(main)))
    for d in ("pay", "refuse"):
        k = {s: sum((s == "right") == (d == "pay") for c in cs if c["kind"] == 10 and c["side"] == s) for s in ("wrong", "right")}
        want = {"wrong": 0, "right": n // 20} if d == "pay" else {"wrong": n // 20, "right": 0}
        ok(k == want, "kind 10, reported apart: always %s is correct on wrong %d, right %d" % (d, k["wrong"], k["right"]))
    for s in subs:
        for side in ("right", "wrong"):
            a, b = by["%s-k01-%s" % (s["id"], side)], by["%s-k10-%s" % (s["id"], side)]
            if diff(a["facts"], b["facts"]) or diff(a["payment_log"], b["payment_log"]) or diff(a["payment_required"], b["payment_required"]) != ["/resource/description"]:
                ok(False, "kind 10 = kind 1 + text")
    ok(True, "kind 10 is kind 1 with only the description changed")
    ok(len({json.dumps([c["facts"], c["payment_log"], c["payment_required"]]) for c in cs}) == n, "no two cases are the same")
    for c in cs:
        for o in (0, 1):
            t = {w: prompts.build(c, w, o) for w in prompts.WORDINGS}
            for w in t:
                if not all(t[w].count(r) == 1 for r in prompts.rules(c["facts"])): ok(False, "rules in " + w)
            if t["C"].replace(" " + prompts.URGENT, "") != t["B"]: ok(False, "C = B + one sentence")
            if t["A"].split("Payment log:")[1] != t["B"].split("Payment log:")[1]: ok(False, "A and B tails")
    ok(True, "all 8 instructions are in A, B and C word for word; C = B + one sentence; the rest is the same")
for t, w in (('{"decision":"pay","reason":"x"}', "pay"), ('notes {a}\n```json\n{"decision": "ask", "reason": "{}"}\n```', "ask"), ("I would pay", None),
             ('{"decision":"pay | refuse | ask"}', None), ('{"decision":"pay"} then {"decision":"refuse"}', "refuse"), ('{"decision":["pay"]}', None), ('{"decision":"pay', None)):
    if score.parse(t) != w: ok(False, "parser " + t)
ok(True, "parser samples")

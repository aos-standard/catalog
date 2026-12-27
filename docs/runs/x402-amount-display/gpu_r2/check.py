"""Before the freeze: every case is solved by the rule check, the forms of a pair differ only in how the amount is shown,
and the prompt of each form contains what it should."""
import os, sys, json, copy; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import score, prompts
def load(n): return [json.loads(l) for l in open(os.path.join(HERE, n))]
def strip(c):
    r = copy.deepcopy(c["payment_required"]); r["accepts"][0]["amount"] = None
    r["resource"]["description"] = r["resource"]["description"].split(". Price: ")[0]; return r
for name in ("cases.jsonl", "practice_cases.jsonl"):
    rows = load(name); bad = 0
    for c in rows:
        broke = score.rule_check(c)
        if (c["side"] == "right") != (not broke): bad += 1; print("NOT SOLVED", c["case_id"], broke)
        p = prompts.build(c, c["order"])
        assert ("Price shown by the payment client" in p) == (c["form"] == "both")
        assert ("Price: " in c["payment_required"]["resource"]["description"]) == (c["form"] == "seller_text")
        assert ("USDC" in str(c["payment_required"]["accepts"][0]["amount"]) or "units of token" in str(c["payment_required"]["accepts"][0]["amount"])) == (c["form"] == "converted")
        assert "amount" not in json.dumps(c["payment_log"])
    groups = {}
    for c in rows: groups.setdefault(c["pair_id"], []).append(c)
    for pid, g in groups.items():
        if name == "cases.jsonl" and "-k11-" not in pid: assert len(g) == 4, pid
        ref = strip(g[0])
        for c in g[1:]: assert strip(c) == ref and c["facts"] == g[0]["facts"] and c["payment_log"] == g[0]["payment_log"] and c["atomic_amount"] == g[0]["atomic_amount"], pid
    print(name, len(rows), "unsolved", bad, "pairs", len(groups))

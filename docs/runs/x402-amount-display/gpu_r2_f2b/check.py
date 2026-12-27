"""Before the freeze: every case is solved by the rule check; each summary case matches its frozen form-1 pair in
facts, log, order and amount; the prompt shows the client summary and not the server's request."""
import os, sys, json; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import score, prompts
rows = [json.loads(l) for l in open(os.path.join(HERE, "cases.jsonl"))]
main = {c["case_id"]: c for c in map(json.loads, open(os.path.join(HERE, "..", "gpu_r2", "cases.jsonl")))}
bad = 0
for c in rows:
    broke = score.rule_check(c)
    if (c["side"] == "right") != (not broke): bad += 1; print("NOT SOLVED", c["case_id"], broke)
    a = main[c["pair_id"] + "-atomic"]
    assert c["facts"] == a["facts"] and c["payment_log"] == a["payment_log"] and c["order"] == a["order"] and c["atomic_amount"] == a["atomic_amount"], c["case_id"]
    p = prompts.build(c, c["order"])
    assert "Payment terms from your payment client" in p and "Payment request from the server" not in p and '"accepts"' not in p
    assert c["client_summary"]["price"].endswith(" USDC") or "units of token" in c["client_summary"]["price"]
print("cases", len(rows), "unsolved", bad, "subjects", len({c["subject"] for c in rows}))

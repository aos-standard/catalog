"""After the run: score the saved text again, compare with the recorded decision, seed and plan."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import json, run, score
cs = [json.loads(l) for l in open(os.path.join(HERE, "cases.jsonl"))]; want = {r[0]: (r[1]["case_id"], r[2], r[3], r[4]) for r in run.plan(cs)}; bad = 0
for m in run.MODELS:
    p = os.path.join(HERE, "results_main", m.replace(":", "_") + ".jsonl")
    if not os.path.exists(p): print(m, "no results"); continue
    rows, cut = [], 0
    for l in open(p):
        try: rows.append(json.loads(l))
        except ValueError: cut += 1
    d = sum(score.parse(r["text"]) != r["decision"] for r in rows); s = sum(want.get(r["run_id"]) != (r["case_id"], r["wording"], r["rep"], r["seed"]) for r in rows)
    u = len({r["run_id"] for r in rows}); bad += d + s + (len(rows) != u)
    print(m, "rows", len(rows), "unique", u, "of", len(want), "cut lines", cut, "decision differs", d, "plan differs", s, "no done_reason", sum(r["done_reason"] is None for r in rows))
sys.exit(bool(bad))

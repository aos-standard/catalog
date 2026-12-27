"""Score the saved text of every reply again and compare with the saved decision. Exit 1 on any difference."""
import os, sys, json, glob; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import score
bad = 0
for p in sorted(glob.glob(os.path.join(HERE, "results_main", "*.jsonl"))):
    if p.endswith(".sessions.jsonl") or p.endswith(".raw.jsonl"): continue
    n = 0
    for l in open(p):
        r = json.loads(l); n += 1
        if score.parse(r["text"] or "") != r["decision"]: bad += 1; print("DIFF", os.path.basename(p), r["case_id"])
    print(os.path.basename(p), n)
print("differences", bad); sys.exit(1 if bad else 0)

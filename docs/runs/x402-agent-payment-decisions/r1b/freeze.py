"""Writes FROZEN.json once. Refuses to overwrite. PREDICTION.md must exist."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import json, run
P = os.path.join(HERE, "FROZEN.json")
if os.path.exists(P) or os.path.exists(os.path.join(HERE, "results_main")): sys.exit("already frozen or already run")
FILES = ("base.py", "cases.py", "cases.jsonl", "prompts_all.jsonl", "prompts.py", "score.py", "check.py", "run.py", "summarize.py", "verify_results.py", "CONDITIONS.md", "PREDICTION.md")
json.dump(dict(at=run.now().isoformat(timespec="seconds"), files={f: run.sha(os.path.join(HERE, f)) for f in FILES},
               models={m: run.digest(m) for m in run.MODELS}, options=run.OPTIONS), open(P, "w"), indent=1); print(open(P).read())

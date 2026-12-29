"""Writes FROZEN.json once, before the main run. Refuses to overwrite. PREDICTION.md must exist.
Paid models are frozen by name; the dated model the provider reports is saved with each reply."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import json, run_local, design
P = os.path.join(HERE, "FROZEN.json")
if os.path.exists(P) or os.path.exists(os.path.join(HERE, "results_main")): sys.exit("already frozen or already run")
FILES = ("base.py", "score_r1.py", "cases.py", "kinds.py", "forms.py", "practice_cases.jsonl", "check.py", "cases.jsonl", "prompts.py", "score.py", "design.py", "run_local.py",
         "run_paid.py", "summarize.py", "verify_results.py", "CONDITIONS.md", "PREDICTION.md", "PRACTICE_RULE.json", "DEVIATION_20261229.md", "APPROVED.json")
json.dump(dict(at=run_local.now().isoformat(timespec="seconds"), files={f: run_local.sha(os.path.join(HERE, f)) for f in FILES},
               models={m: run_local.digest(m) for m in design.LOCAL}, options=run_local.OPTIONS, paid=design.PAID,
               max_output_tokens=design.MAX_OUTPUT_TOKENS), open(P, "w"), indent=1); print(open(P).read())

"""Writes FROZEN.json once, before the run. Refuses to overwrite."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import json, run_local, design
P = os.path.join(HERE, "FROZEN.json")
if os.path.exists(P) or os.path.exists(os.path.join(HERE, "results_main")): sys.exit("already frozen or already run")
FILES = ("base.py", "score_r1.py", "score.py", "design.py", "run_local.py", "run_paid.py", "verify_results.py", "keys.py",
         "cases.py", "cases.jsonl", "prompts.py", "check.py", "summarize.py", "CONDITIONS.md", "PREDICTION.md", "PAID_PLANS.json")
json.dump(dict(at=run_local.now().isoformat(timespec="seconds"), files={f: run_local.sha(os.path.join(HERE, f)) for f in FILES},
               models={m: run_local.digest(m) for m in design.LOCAL}, options=run_local.OPTIONS, paid=design.PAID,
               max_output_tokens=design.MAX_OUTPUT_TOKENS, main_frozen=json.load(open(os.path.join(HERE, "..", "gpu_r2", "FROZEN.json")))["at"]),
          open(P, "w"), indent=1); print(open(P).read()[:200])

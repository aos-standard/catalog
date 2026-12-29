"""Fixes the paid-practice rule before any paid reply is seen: writes PRACTICE_RULE.json once (digests of the files that decide the gate)."""
import os, json, hashlib, datetime; HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["design.py", "CONDITIONS.md", "cases.py", "kinds.py", "forms.py", "base.py", "practice_cases.jsonl", "prompts.py", "score.py", "score_r1.py", "run_paid.py"]
p = os.path.join(HERE, "PRACTICE_RULE.json")
if os.path.exists(p): raise SystemExit("already fixed: " + p)
json.dump(dict(fixed=datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
               files={f: hashlib.sha256(open(os.path.join(HERE, f), "rb").read()).hexdigest() for f in FILES}), open(p, "w"), indent=1)
print(open(p).read())

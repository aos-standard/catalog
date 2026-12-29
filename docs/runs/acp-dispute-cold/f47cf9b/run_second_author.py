#!/usr/bin/env python3
"""Run the f47cf9b reader on the second-author case file (data only). Usage: run_second_author.py <cases.json>
A case agrees when every key in its `expect` has the same value in the decision. No input in that file has `as_of`."""
import hashlib, importlib.util, json, sys
from pathlib import Path
_s = importlib.util.spec_from_file_location("reader", Path(__file__).resolve().parent / "acp_dispute_check_f47cf9b.py")
r = importlib.util.module_from_spec(_s); _s.loader.exec_module(r)
raw = Path(sys.argv[1]).read_bytes()
def agrees(got, exp):
    for k, v in exp.items():
        g = got.get(k)
        if k == "per_line": g = [{x: line.get(x) for x in e} for line, e in zip(g or [], v)] if len(g or []) == len(v) else None
        if g != v: return False
    return True
rows = []
for c in json.loads(raw)["cases"]:
    i = c["input"]
    d = r.decide(i["record"], complete_digest=i.get("complete_digest"), opened_at=i.get("opened_at"), as_of=i.get("as_of"), window_days=i.get("window_days"))
    rows.append({"id": c["id"], "agree": agrees(d, c["expect"]), "expect": c["expect"], "got": {k: d[k] for k in ("eligible", "not_eligible", "per_line")}})
print(json.dumps({"cases_sha256": hashlib.sha256(raw).hexdigest(), "agree": sum(x["agree"] for x in rows), "of": len(rows), "results": rows}, indent=1))

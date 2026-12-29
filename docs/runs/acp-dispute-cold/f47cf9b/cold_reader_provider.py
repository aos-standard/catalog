#!/usr/bin/env python3
"""Adapter: one case `input` on stdin -> the reader's decision as JSON on stdout. Reader file = first argument.
Same as harness-7cab286/adapter, plus `reference_form` when the reader returns it."""
import importlib.util, json, sys
from pathlib import Path
_s = importlib.util.spec_from_file_location("reader", Path(sys.argv[1]).resolve())
r = importlib.util.module_from_spec(_s); _s.loader.exec_module(r)
i = json.load(sys.stdin)
d = r.decide(i["record"], complete_digest=i.get("complete_digest"), opened_at=i.get("opened_at"),
             as_of=i.get("as_of"), window_days=i.get("window_days"))
out = {k: d[k] for k in ("eligible", "not_eligible", "approval_bound", "per_line", "reference_form", "reference_forms") if k in d}
if "determination" in i:
    t = r.check_determination(i["determination"], i["record"], d)
    out.update(det_ok=t["ok"], det_problems=t["problems"])
json.dump(out, sys.stdout)

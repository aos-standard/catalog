#!/usr/bin/env python3
"""usage: run610.py AS.py out.json   Baseline, the 22 earlier removals and the 9 extra ones, against the earlier
checks (scenarios.py) and the three new ones (probes610.py), for a public and a confidential client."""
import json, os, sys, types, io, contextlib, ast
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import scenarios as S, probes610 as P
from extra_removals import EXTRA, apply
SRC = open(sys.argv[1]).read()
tree = ast.parse(open(os.path.join(HERE, "mutants.py")).read())
M = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "M")
def mod(src):
    m = types.ModuleType("a"); exec(compile(src, "as", "exec"), m.__dict__); return m
RES = "https://mcp.example.com"
def run(src):
    old = {k: v[0] for k, v in S.run_all(mod(src)).items()}
    a = mod(src); S.configure(a); new = {}
    _, md = S.metadata_scenario(a, a.ISSUER)
    if md is None:
        md = a.metadata()
    for label, cid, sec in (("public", "public-client", None), ("confidential", "confidential-client", "s3cret")):
        for k, v in P.run(a, md, cid, sec, RES).items():
            new["%s[%s]" % (k, label)] = list(v)
    return old, new
bo, bn = run(SRC)
rows = []
for group, items in (("earlier 22", [(n, None, SRC.replace(x, y, 1)) for n, x, y in M if SRC.count(x) == 1 or sys.exit(n)]),
                     ("extra", [(e[0], e[1], apply(SRC, e)) for e in EXTRA])):
    for name, aim, src in items:
        o, n = run(src)
        rows.append({"group": group, "removal": name, "aimed_at": aim,
                     "current_checks_changed": {k: [bo[k], o.get(k)] for k in bo if o.get(k) != bo[k]},
                     "new_checks_changed": {k: [bn[k][0]] + n[k] for k in bn if n[k][0] != bn[k][0]},
                     "new_checks": n})
json.dump({"baseline": {"current": bo, "new": bn}, "removals": rows}, open(sys.argv[2], "w"), indent=1)
print("BASE", bo); [print("BASE", k, v) for k, v in bn.items()]
for r in rows:
    print("%-10s cur=%s new=%s | %s %s" % (r["group"], "Y" if r["current_checks_changed"] else "-", "Y" if r["new_checks_changed"] else "-", r["removal"], json.dumps(r["new_checks_changed"]) if r["new_checks_changed"] else ""))

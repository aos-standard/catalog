#!/usr/bin/env python3
"""Multiple-signature mutants of the v2b reader, run on (a) the fixture vectors and (b) the fixture plus the proposed
vectors of build_proposed_v4.py. Each mutant is one exact text replacement in the reader; a probe asserts it applies.
usage: mutants_v4.py READER_FILE fixture.json proposed_v4.json out.json"""
import json, sys, os, tempfile, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_v3

rf, fx, pv, out = sys.argv[1:5]
SRC = open(rf).read()
LOOP_OK = '''        if ok:
            return {"ok": True, "reason": "ok", "base": base, "label": label}
        if first is None:
            first = {"ok": False, "reason": reason, "base": base, "label": label}
    return first'''
M = [
    ("only the first Agent-DID label is checked",
     LOOP_OK, LOOP_OK.replace("    return first", "        return first\n    return first")),
    ("the reason is the last Agent-DID label's, not the first",
     "        if first is None:\n            first = {", "        if True:\n            first = {"),
    ("the reason is tag_mismatch when the first label is not an Agent-DID signature",
     "    first = None\n    for label, (_k, items, params) in tagged:",
     "    first = None\n    if dict(labels[0][1][2]).get(\"tag\") != \"agent-did\":\n        first = {\"ok\": False, \"reason\": \"tag_mismatch\", \"base\": None, \"label\": labels[0][0]}\n    for label, (_k, items, params) in tagged:"),
    ("a label of another profile makes the request fail",
     "        if not tagged:\n            return {\"ok\": False, \"reason\": \"tag_mismatch\"",
     "        if len(tagged) != len(labels):\n            return {\"ok\": False, \"reason\": \"tag_mismatch\""),
    ("only the first label of Signature-Input is considered",
     "    labels = [(l, m) for l, m in inputs if m[0] == \"inner\" and l in sigs]",
     "    labels = [(l, m) for l, m in inputs if m[0] == \"inner\" and l in sigs][:1]"),
]

def split(path, d):
    subprocess.run([sys.executable, "-I", "-B", os.path.join(os.path.dirname(os.path.abspath(__file__)), "split_http_v3.py"), path, d],
                   check=True, stdout=subprocess.DEVNULL)
    return json.load(open(os.path.join(d, "http_inputs.json"))), {e["n"]: e for e in json.load(open(os.path.join(d, "http_expected_SEALED.json")))}

def outcome(x):
    return [tuple(s) for s in x["steps"]] if "steps" in x else (tuple(zip(x["sequence"], x["reasons"])) if "sequence" in x else (x["ok"], x["reason"]))

def expected(e):
    if "steps" in e: return [(s["expected"], s.get("reason")) for s in e["steps"]]
    if "expectedSequence" in e: return tuple(zip(e["expectedSequence"], e["expectedReasons"]))
    return (e["expected"], e.get("reason"))

def differs(src, H, E):
    rows = run_v3.run(run_v3.load("m", src), H)
    return {E[x["n"]]["id"] for x in rows if outcome(x) != expected(E[x["n"]])}

F = json.load(open(fx, encoding="utf-8")); P = json.load(open(pv, encoding="utf-8"))
tmp = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(out)))
combo = dict(F); combo["vectors"] = F["vectors"] + P["vectors"]
cpath = os.path.join(tmp, "combo.json"); json.dump(combo, open(cpath, "w"), ensure_ascii=False)
Hf, Ef = split(fx, os.path.join(tmp, "f")); Hc, Ec = split(cpath, os.path.join(tmp, "c"))
base_f, base_c = differs(SRC, Hf, Ef), differs(SRC, Hc, Ec)
pids = {v["id"] for v in P["vectors"]}
res = {"reader_sha256": __import__("hashlib").sha256(SRC.encode()).hexdigest(),
       "baseline_fixture_differs": sorted(base_f), "baseline_with_proposed_differs": sorted(base_c),
       "proposed_agree_with_reader": sorted(pids - base_c), "mutants": []}
for name, a, b in M:
    assert SRC.count(a) == 1, name
    src = SRC.replace(a, b, 1)
    f = sorted(differs(src, Hf, Ef) - base_f); c = sorted(differs(src, Hc, Ec) - base_c)
    res["mutants"].append({"mutant": name, "caught_by_fixture": f, "caught_by_proposed": sorted(set(c) & pids)})
json.dump(res, open(out, "w"), indent=1, ensure_ascii=False)
__import__("shutil").rmtree(tmp)
print("baseline fixture differs:", res["baseline_fixture_differs"])
print("baseline with proposed differs:", res["baseline_with_proposed_differs"])
print("proposed that the reader agrees with:", res["proposed_agree_with_reader"])
for x in res["mutants"]:
    print("%-80s fixture: %-45s proposed: %s" % (x["mutant"], ",".join(x["caught_by_fixture"]) or "-", ",".join(x["caught_by_proposed"]) or "-"))

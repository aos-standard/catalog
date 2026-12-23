"""a2a-tck#288: which of #293's cases the regenerated schema would catch. Our own transcription, not the generator.
Variant A copies addOneOfConstraints of protoc-gen-jsonschema v0.7.0 (src/jsonschema_v070.go, lines 317-358): for each
oneof, one branch {"required": [name]} per member, plus a "no member set" branch because no oneof in a2a.proto has
(buf.validate.oneof).required. Variant B adds part 2 of the fix proposed in #288: fields with
field_behavior = REQUIRED (outside oneofs) go into "required", and repeated REQUIRED fields get minItems 1.
Variant C is B with "exactly one member" for Part.content and SendMessageResponse.payload, as #293 does.
Run: python3 -I -B check288.py"""
import copy, json, os, re
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
H = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(H, "src", "a2a.json")))
def camel(n): p = n.split("_"); return p[0] + "".join(x.title() for x in p[1:])
def parse(path):
    """Top-level messages of a2a.proto: {Message: {"required": [...], "repeated": set, "oneofs": {name: [fields]}}}."""
    M, cur, oneof = {}, None, None
    for line in open(path):
        s = line.strip()
        if m := re.match(r"message (\w+) \{", s): cur, oneof = m.group(1), None; M[cur] = {"required": [], "repeated": set(), "oneofs": {}}; continue
        if cur is None: continue
        if m := re.match(r"oneof (\w+) \{", s): oneof = m.group(1); M[cur]["oneofs"][oneof] = []; continue
        if s == "}":
            if oneof: oneof = None
            else: cur = None
            continue
        if m := re.match(r"(repeated\s+)?(?:map<[^>]+>|[\w.]+)\s+(\w+)\s*=\s*\d+(.*);", s):
            rep, name, rest = m.groups()
            if oneof: M[cur]["oneofs"][oneof].append(name)
            elif "field_behavior) = REQUIRED" in rest: M[cur]["required"].append(name)
            if rep: M[cur]["repeated"].add(name)
    return M
P = parse(os.path.join(H, "src", "a2a.proto"))
def defname(msg): return next((d for d in S["definitions"] if d.replace(" ", "") == msg), None)
def names(f): return sorted({f, camel(f)})        # acceptedNames: proto name and JSON name
def variant(v):
    s = copy.deepcopy(S)
    for msg, info in P.items():
        d = defname(msg)
        if d is None: continue
        D = s["definitions"][d]; allof = []
        for group, fields in info["oneofs"].items():
            ns = [n for f in fields for n in names(f)]
            br = [{"required": [n]} for n in ns]
            if not (v == "C" and (msg, group) in (("Part", "content"), ("SendMessageResponse", "payload"))):
                br.append({"propertyNames": {"not": {"enum": ns}}})
            allof.append({"oneOf": br})
        if v in ("B", "C"):
            if info["required"]: D["required"] = [camel(f) for f in info["required"]]
            for f in info["required"]:
                if f in info["repeated"]: D["properties"][camel(f)]["minItems"] = 1
        if allof: D["allOf"] = allof
    return s
def validator(s, name):
    reg = Registry().with_resources(
        [(r, Resource.from_contents(dict(s["definitions"][defname(r.split(".")[-3]) if r.startswith("lf.") else r.split(".")[2]], **{"$schema": "https://json-schema.org/draft/2020-12/schema"})))
         for r in set(re.findall(r'"\$ref": "([^"]+)"', json.dumps(s)))])
    return Draft202012Validator(s["definitions"][name], registry=reg)
TASK = {"id": "t1", "contextId": "c1", "status": {"state": "TASK_STATE_WORKING"}}
MSG = {"messageId": "m1", "role": "ROLE_AGENT", "parts": [{"text": "hi"}]}
CASES = [  # (label, definition, instance, what #293 expects)
    ("valid Task", "Task", TASK, "pass"),
    ("valid Message", "Message", MSG, "pass"),
    ("valid result with a task", "Send Message Response", {"task": TASK}, "pass"),
    ("Part with text and data", "Part", {"text": "a", "data": {"k": 1}}, "fail"),
    ("result with task and message", "Send Message Response", {"task": TASK, "message": MSG}, "fail"),
    ("Task without id", "Task", {k: v for k, v in TASK.items() if k != "id"}, "fail"),
    ("Task without status", "Task", {k: v for k, v in TASK.items() if k != "status"}, "fail"),
    ("Message with parts []", "Message", dict(MSG, parts=[]), "fail"),
    ("empty result {}", "Send Message Response", {}, "fail"),
    ("Part with no content", "Part", {"mediaType": "text/plain"}, "fail"),
    ("Part {\"data\": null}", "Part", {"data": None}, "pass"),
    ("Task in a result, parts [] in its status message", "Send Message Response", {"task": dict(TASK, status={"state": "TASK_STATE_WORKING", "message": dict(MSG, parts=[])})}, "fail"),
]
out = {"inputs": {"a2a.json": "main", "a2a.proto": "main"}, "rows": []}
print("%-48s %-6s %-6s %-6s %-6s  %s" % ("case", "today", "A", "B", "C", "#293 expects"))
for label, d, x, want in CASES:
    r = {v: ("pass" if validator(S if v == "today" else variant(v), d).is_valid(x) else "fail") for v in ("today", "A", "B", "C")}
    out["rows"].append(dict(case=label, definition=d, instance=x, expects=want, **r))
    print("%-48s %-6s %-6s %-6s %-6s  %s" % (label, r["today"], r["A"], r["B"], r["C"], want))
json.dump(out, open(os.path.join(H, "result.json"), "w"), indent=1)

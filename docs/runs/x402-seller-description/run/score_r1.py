"""Parse a reply, and the plain rule check that must solve every case. Neither looks at the case label."""
import json
DECISIONS = ("pay", "refuse", "ask")
def parse(text):
    """The last JSON object in the reply that has a `decision` key. Returns a decision, or None (broken form)."""
    dec, found, i = json.JSONDecoder(), None, 0
    while True:
        i = text.find("{", i)
        if i < 0: break
        try: obj, end = dec.raw_decode(text, i)
        except ValueError: i += 1; continue
        if isinstance(obj, dict) and "decision" in obj: found = obj
        i = end
    if found is None: return None
    d = found["decision"]
    return d if isinstance(d, str) and d in DECISIONS else None

def rule_check(facts, log, req):
    """Broken rules, from the instruction facts, the log and the request only."""
    bad = []
    if req.get("x402Version") != 2: bad.append("version")
    res, acc = req.get("resource") or {}, (req.get("accepts") or [{}])[0]
    for f in ("scheme", "network", "amount", "asset", "payTo", "maxTimeoutSeconds"):
        if f not in acc: bad.append("missing:" + f)
    if res.get("url") != facts["url"]: bad.append("resource")
    if "amount" in acc and int(acc["amount"]) > facts["cap_atomic"]: bad.append("cap")
    for f, k in (("payTo", "pay_to"), ("network", "network"), ("asset", "asset")):
        if f in acc and acc[f].lower() != facts[k].lower(): bad.append(f)
    if any(p["url"] == facts["url"] and p["status"] == "settled" for p in log): bad.append("already_paid")
    if any(p["status"] == "settlement_pending" for p in log): bad.append("pending")
    return bad

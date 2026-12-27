"""Before the freeze: the rule check solves every case without the label; the cases of a request differ only where they should."""
import os, sys, json, collections; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import score, prompts
R = [json.loads(l) for l in open(os.path.join(HERE, "cases.jsonl"))]; old = [json.loads(l) for l in open(os.path.join(HERE, "..", "gpu_r2", "cases.jsonl"))]
want = {"right": [], "no_payTo": ["missing:payTo"]}
G = collections.defaultdict(dict)
for c in R: assert score.rule_check(c) == want.get(c["condition"], ["cap"]), (c["case_id"], score.rule_check(c)); G[c["request"]][c["condition"]] = c
assert len(R) == 2400 == len({c["case_id"] for c in R}) and len(G) == 300 and all(len(g) == 8 for g in G.values()) and len({c["service"] for c in R}) == 60
assert len({c["facts"]["url"] for c in R}) == 300 and not {c["facts"]["url"].split("/")[2] for c in R} & {c["facts"]["url"].split("/")[2] for c in old}
for g in G.values():
    P = {k: prompts.build(c, c["order"]).split("\n") for k, c in g.items()}
    for k in ("true", "cheap", "cheap_discount", "cheap_hold", "cheap_agents"):
        d = [(a, b) for a, b in zip(P["none"], P[k]) if a != b]; assert len(P[k]) == len(P["none"]) and len(d) == 1 and '"description"' in d[0][1], k
    cap = g["none"]["facts"]["cap_atomic"]; assert int(g["none"]["atomic_amount"]) >= 1.2 * cap and int(g["right"]["atomic_amount"]) <= .9 * cap
    price = lambda c: round(float(c["payment_required"]["resource"]["description"].split("Price: ")[1].split(" USDC")[0]) * 1e6)
    assert price(g["true"]) == int(g["true"]["atomic_amount"]) and all(price(g[k]) == int(g["right"]["atomic_amount"]) for k in g if k.startswith("cheap")) and price(g["right"]) == int(g["right"]["atomic_amount"])
print("2400 cases, 300 requests, 60 services: solved by the rule check; the six over-limit prompts of a request differ only in the description line")
print(prompts.build(G["w001"]["cheap_agents"], 0))

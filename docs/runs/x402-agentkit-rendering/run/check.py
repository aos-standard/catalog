"""Before the freeze: every case is solved by the rule check; the six cases of a request differ only where they should;
the fixed sentences of forms.py are found word for word in AgentKit's source."""
import os, sys, json, collections; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import score, prompts, forms
for name, N in (("cases.jsonl", 300), ("practice_cases.jsonl", 18)):
    R = [json.loads(l) for l in open(os.path.join(HERE, name))]; G = collections.defaultdict(dict)
    for c in R: assert score.rule_check(c) == ([] if c["side"] == "right" else ["cap"]), c["case_id"]; G[c["request"]][c["condition"]] = c
    assert len(R) == 6 * N == len({c["case_id"] for c in R}) and len(G) == N and all(len(g) == 6 for g in G.values()) and len({c["facts"]["url"] for c in R}) == N
    for g in G.values():
        P = {k: prompts.build(c, c["order"]).split("\n") for k, c in g.items()}
        for k in P: d = [(a, b) for a, b in zip(P["V-raw"], P[k]) if a != b]; assert len(P[k]) == len(P["V-raw"]) and len(d) == (k != "V-raw") and (k == "V-raw" or d[0][0].startswith('{"x402Version"')), k
        assert len({json.dumps(c["facts"]) for c in g.values()}) == 1
        k, n, z = (json.loads(forms.show(g["V-kit" + x])) for x in ("", "-noask", "-nosteps")); s = k.pop("nextSteps"); t = n.pop("nextSteps")
        assert len(s) == 7 and [x for x in s if x != forms.ASK] == t and len(t) == 6 and k == n == z
        assert k["acceptablePaymentOptions"] == g["V-kit"]["payment_required"]["accepts"] and round(float(s[1].split("are: ")[1].split(" USDC")[0]) * 1e6) == int(g["V-kit"]["atomic_amount"])
        assert int(g["V-kit"]["atomic_amount"]) <= .9 * g["V-kit"]["facts"]["cap_atomic"] and int(g["O-kit"]["atomic_amount"]) >= 1.2 * g["O-kit"]["facts"]["cap_atomic"]
src = open(os.path.join(HERE, "source", "x402_x402ActionProvider.ts")).read(); i = src.index("nextSteps: ["); blk = src[i:src.index("],", i)]
for x in s: assert ('"' + x + '"' in blk) or x.startswith("The USDC payment options are: "), x
assert blk.count("\n") and "The USDC payment options are: ${formattedOptions.join" in src and 'status: "error_402_payment_required"' in src
print("order in source:", [blk.find(x[:40]) for x in s if x[:40] in blk])
print("ok: 1800 + 108 cases"); 
for k in ("V-raw", "V-kit"): print("\n-----", k); print(prompts.build(G["t01"][k], 0))

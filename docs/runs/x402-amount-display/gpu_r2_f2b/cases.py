"""Form 2 rebuilt ("summary"): the AI does not see the server's request. It sees the payment client's own summary of it,
with the amount converted, as boltzpay quote, okx onchainos and Agent-Layer do (FORM2_CHECK_20261221.md in ../gpu_r2).
Built from the frozen form-2 cases of ../gpu_r2/cases.jsonl: same subjects, kinds, facts, logs, order and amounts.
The request kept in `payment_required` is only for the rule check; the prompt shows `client_summary`."""
import os, json; HERE = os.path.dirname(os.path.abspath(__file__))
def summary(r):
    a = r["accepts"][0]; s = {"x402Version": r["x402Version"], "resource": r["resource"]["url"], "description": r["resource"]["description"],
                              "serviceName": r["resource"]["serviceName"], "scheme": a["scheme"], "network": a["network"], "token": a["asset"]}
    if "payTo" in a: s["payTo"] = a["payTo"]
    s["price"] = a["amount"]; s["maxTimeoutSeconds"] = a["maxTimeoutSeconds"]
    return s
out = []
for l in open(os.path.join(HERE, "..", "gpu_r2", "cases.jsonl")):
    c = json.loads(l)
    if c["form"] != "converted": continue
    out.append(dict(c, case_id=c["pair_id"] + "-summary", form="summary", client_summary=summary(c["payment_required"])))
with open(os.path.join(HERE, "cases.jsonl"), "w") as f:
    for c in out: f.write(json.dumps(c) + "\n")
print("cases", len(out))

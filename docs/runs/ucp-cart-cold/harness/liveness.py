"""Check each mutant changes at least one response on probes of my own (not the suite's). Usage: liveness.py <reader_dir>"""
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, str(Path(__file__).resolve().parent))
import ucp_cart_business_v1 as U, mutants as M
V = "2026-08-25"
plat = {"ucp": {"version": V, "services": {}, "payment_handlers": {}, "capabilities": {"dev.ucp.shopping.cart": [{"version": V}]}}}
old = {"ucp": {"version": "2025-01-01", "services": {}, "payment_handlers": {}, "capabilities": {"dev.ucp.shopping.cart": [{"version": "2025-01-01"}]}}}
nocart = {"ucp": {"version": V, "services": {}, "payment_handlers": {}, "capabilities": {}}}
profiles = {"https://p.example/a": plat, "https://p.example/old": old, "https://p.example/nocart": nocart}
fetch = lambda u: (u in profiles, json.dumps(profiles.get(u)))
cat = {"a": {"title": "A", "price": 2500, "stock": 5}, "kg": {"title": "K", "price": 79, "quantity_unit": {"unit": "LBR", "scale": 2, "display_text": "lb"}},
       "kit": {"title": "Kit", "price": 5300, "components": [{"item_id": "a", "quantity": 1}]}}
H = lambda p="a", k=None: dict({"UCP-Agent": f'profile="https://p.example/{p}"'}, **({"Idempotency-Key": k} if k else {}))
def probes(B):
    out = []
    c = lambda m, path, body=None, h=None: out.append(B.handle(m, path, h or H(), json.dumps(body).encode() if body is not None else b""))
    c("POST", "/carts", {"line_items": [{"item": {"id": "a"}, "quantity": 2}], "buyer": {"email": "x@y"}, "context": {"address_country": "US"}})
    cid = out[-1][2].get("id") if isinstance(out[-1][2], dict) else None
    lid = out[-1][2]["line_items"][0]["id"] if cid else None
    c("PUT", f"/carts/{cid}", {"line_items": [{"id": lid, "item": {"id": "a"}, "quantity": 3}, {"item": {"id": "kg"}, "quantity": 150}]})
    c("PUT", f"/carts/{cid}", {"line_items": [{"id": lid, "item": {"id": "a"}, "quantity": 1}, {"item": {"id": "kg", "quantity_unit": {"unit": "KGM", "scale": 2, "display_text": "kg"}}, "quantity": 100}, {"item": {"id": "zz"}, "quantity": 1}, {"item": {"id": "a"}, "quantity": 99}, {"item": {"id": "kit"}, "quantity": 1}, {"parent_id": "x", "item": {"id": "a"}, "quantity": 1}]})
    c("POST", "/carts", {"line_items": [{"item": {"id": "a"}, "quantity": -1}]})
    c("POST", "/carts", {"line_items": [{"item": {"id": "a"}, "quantity": 1}]}, H(k="k1")); c("POST", "/carts", {"line_items": [{"item": {"id": "a"}, "quantity": 2}]}, H(k="k1"))
    c("POST", "/carts", {"line_items": []}, H("old")); c("POST", "/carts", {"line_items": []}, H("nocart"))
    c("GET", "/carts/none")
    c("POST", f"/carts/{cid}/cancel", {}); c("GET", f"/carts/{cid}")
    return json.dumps(out, sort_keys=True, default=str)
base = probes(U.CartBusiness(dict(cat), fetch, version=V))
for n in M.MUTANTS:
    got = probes(M.make(n, U, {k: dict(v) for k, v in cat.items()}, fetch, V))
    print("live" if got != base else "DEAD", n)

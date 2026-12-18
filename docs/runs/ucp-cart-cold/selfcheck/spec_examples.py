"""Pre-freeze check against the specification's own examples only. Usage: python3 -I -B spec_examples.py <reader_dir>"""
import json, sys
sys.path.insert(0, sys.argv[1])
import ucp_cart_business_v1 as U
V = "2026-01-23"
plat = {"ucp": {"version": V, "services": {}, "payment_handlers": {}, "capabilities": {"dev.ucp.shopping.cart": [{"version": V}]}}}
def fetch(url): return (url == "https://platform.example/profile", json.dumps(plat))
cat = {"item_123": {"title": "Red T-Shirt", "price": 2500}, "item_456": {"title": "Blue Jeans", "price": 7500},
       "var_bananas": {"title": "Bananas", "price": 79, "quantity_unit": {"unit": "LBR", "scale": 2, "display_text": "lb", "increment": 25}},
       "var_fasteners": {"title": "Stainless Steel Fasteners", "price": 1299, "quantity_unit": {"unit": "KGM", "scale": 2, "display_text": "kg"}},
       "gone": {"title": "Gone", "price": 1, "stock": 0}}
B = U.CartBusiness(cat, fetch, version=V)
H = {"UCP-Agent": 'profile="https://platform.example/profile"', "Content-Type": "application/json"}
def call(m, p, body=None, h=H):
    s, _, b = B.handle(m, p, h, json.dumps(body).encode() if body is not None else b"")
    return s, b
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)
s, b = call("POST", "/carts", {"line_items": [{"item": {"id": "item_123"}, "quantity": 2}], "context": {"address_country": "US", "address_region": "CA", "postal_code": "94105"}})
check("create 201", s == 201); check("create totals 5000", [t["amount"] for t in b["totals"]] == [5000, 5000]); cid = b["id"]; lid = b["line_items"][0]["id"]
check("line totals", b["line_items"][0]["totals"] == [{"type": "subtotal", "amount": 5000}, {"type": "total", "amount": 5000}])
check("caps cart only", list(b["ucp"]["capabilities"]) == ["dev.ucp.shopping.cart"])
s, b = call("PUT", f"/carts/{cid}", {"line_items": [{"item": {"id": "item_123"}, "id": lid, "quantity": 3}, {"item": {"id": "item_456"}, "quantity": 1}]})
check("update totals 15000", s == 200 and b["totals"][0]["amount"] == 15000 and b["line_items"][0]["id"] == lid)
s, b = call("PUT", f"/carts/{cid}", {"line_items": [{"item": {"id": "var_bananas"}, "quantity": 150}]})
check("bananas 119 + echo unit", b["line_items"][0]["totals"][0]["amount"] == 119 and b["line_items"][0]["item"]["quantity_unit"]["unit"] == "LBR")
s, b = call("PUT", f"/carts/{cid}", {"line_items": [{"item": {"id": "var_fasteners"}, "quantity": 150}]})
fl = b["line_items"][0]["id"]
s, b = call("PUT", f"/carts/{cid}", {"line_items": [{"id": fl, "item": {"id": "var_fasteners", "quantity_unit": {"unit": "LBR", "scale": 2, "display_text": "lb"}}, "quantity": 275}]})
check("mismatch keeps 150 (1949)", b["line_items"][0]["quantity"] == 150 and b["line_items"][0]["totals"][0]["amount"] == 1949)
check("mismatch message", b["messages"][0]["code"] == "quantity_unit_mismatch" and b["messages"][0]["path"] == "$.line_items[0].item.quantity_unit")
s, b = call("POST", f"/carts/{cid}/cancel", {})
check("cancel returns state", s == 200 and b["id"] == cid)
s, b = call("GET", f"/carts/{cid}")
check("after cancel not_found", b["ucp"]["status"] == "error" and b["messages"][0]["code"] == "not_found" and "id" not in b)
s, b = call("POST", "/carts", {"line_items": [{"item": {"id": "gone"}, "quantity": 1}]})
check("all out of stock -> error", s == 200 and b["ucp"]["status"] == "error" and b["messages"][0]["code"] == "out_of_stock")
s, b = call("POST", "/carts", {"line_items": []}, {"Content-Type": "application/json"})
check("no UCP-Agent -> 400", s == 400 and b["code"] == "invalid_profile_url")
h2 = dict(H, **{"Idempotency-Key": "550e8400-e29b-41d4-a716-446655440000"})
s1, b1 = call("POST", "/carts", {"line_items": [{"item": {"id": "item_123"}, "quantity": 1}]}, h2)
s2, b2 = call("POST", "/carts", {"line_items": [{"item": {"id": "item_123"}, "quantity": 1}]}, h2)
s3, b3 = call("POST", "/carts", {"line_items": [{"item": {"id": "item_123"}, "quantity": 2}]}, h2)
check("idempotent replay same id", b1["id"] == b2["id"]); check("idempotent mismatch 409", s3 == 409)
print("ALL OK" if ok else "SOME FAILED")

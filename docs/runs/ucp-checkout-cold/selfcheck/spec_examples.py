"""Pre-freeze check against the specification's own examples and MUST rules only.
Usage: python3 -I -B spec_examples.py <reader_dir>"""
import json, sys
sys.path.insert(0, sys.argv[1])
import ucp_checkout_business_v1 as U
V = "2026-01-23"
CO, CART = "dev.ucp.shopping.checkout", "dev.ucp.shopping.cart"


def platform(caps):
    return {"ucp": {"version": V, "services": {}, "payment_handlers": {}, "capabilities": {c: [{"version": V}] for c in caps}}}


PROFILES = {"https://platform.example/profile": platform([CO, CART]),
            "https://checkout-only.example/profile": platform([CO])}


def fetch(url):
    return (url in PROFILES, json.dumps(PROFILES.get(url)))


cat = {"item_123": {"title": "Red T-Shirt", "price": 2500}, "item_456": {"title": "Blue Jeans", "price": 5000, "stock": 12},
       "gone": {"title": "Gone", "price": 1, "stock": 0}, "review": {"title": "High value", "price": 60000, "requires_buyer_review": True}}


def biz(**kw):
    return U.CommerceBusiness(cat, fetch, version=V, recognized_claims={"org.example.student"}, **kw)


H = {"UCP-Agent": 'profile="https://platform.example/profile"', "Content-Type": "application/json"}
H1 = {"UCP-Agent": 'profile="https://checkout-only.example/profile"', "Content-Type": "application/json"}
B = biz()


def call(m, p, body=None, h=H, b=None):
    s, _, r = (b or B).handle(m, p, h, json.dumps(body).encode() if body is not None else b"")
    return s, r


ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name)


PAY = {"instruments": [{"id": "pi_1", "handler_id": "pay_1", "type": "card", "selected": True}]}
EMAIL = {"email": "buyer@example.com"}

# REST Create Checkout example
s, b = call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "item_123"}, "quantity": 2}]})
check("create 201 incomplete", s == 201 and b["status"] == "incomplete")
check("missing buyer email message", {"type": "error", "code": "missing", "path": "$.buyer.email", "content": "Buyer email is required", "severity": "recoverable"} in b["messages"])
check("line totals 5000", b["line_items"][0]["totals"] == [{"type": "subtotal", "amount": 5000}, {"type": "total", "amount": 5000}])
check("caps checkout only + handlers", list(b["ucp"]["capabilities"]) == [CO] and "payment_handlers" in b["ucp"])
check("continue_url https, links, expires +6h", b["continue_url"].startswith("https://") and b["links"] and b["expires_at"] == "2026-01-01T06:00:00Z")
cid = b["id"]
# all out of stock: error response, no resource
s, b = call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "gone"}, "quantity": 1}]})
check("all OOS error response", s == 200 and b["ucp"]["status"] == "error" and "id" not in b and b["messages"][0]["severity"] == "unrecoverable" and b["continue_url"])
# Business Outcomes example: requested 100, only 12
s, b = call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "item_456"}, "quantity": 100}]})
check("quantity_adjusted 12", b["line_items"][0]["quantity"] == 12 and any(m["code"] == "quantity_adjusted" and m["path"] == "$.line_items[0].quantity" for m in b["messages"]))
# neither item source
n = len(B.checkouts)
s, b = call("POST", "/checkout-sessions", {"buyer": EMAIL})
check("no item source rejected, nothing created", s == 400 and len(B.checkouts) == n)
# cart_id without the cart negotiated
s, b = call("POST", "/checkout-sessions", {"cart_id": "cart_1", "line_items": [{"item": {"id": "item_123"}, "quantity": 1}]}, h=H1)
check("cart_id without cart rejected", s == 400 and len(B.checkouts) == n)
# cart conversion, idempotent
s, c = call("POST", "/carts", {"line_items": [{"item": {"id": "item_123"}, "quantity": 3}], "buyer": EMAIL})
s, b = call("POST", "/checkout-sessions", {"cart_id": c["id"], "line_items": [{"item": {"id": "item_456"}, "quantity": 1}]})
check("cart contents win", s == 201 and [li["item"]["id"] for li in b["line_items"]] == ["item_123"] and b["line_items"][0]["quantity"] == 3 and "cart_id" not in b)
s, b2 = call("POST", "/checkout-sessions", {"cart_id": c["id"]})
check("idempotent conversion", b2["id"] == b["id"])
# ready -> complete (sync)
s, b = call("PUT", f"/checkout-sessions/{cid}", {"line_items": [{"item": {"id": "item_123"}, "quantity": 2}], "buyer": EMAIL})
check("ready_for_complete", b["status"] == "ready_for_complete" and "messages" not in b)
s, b = call("POST", f"/checkout-sessions/{cid}/complete", {"payment": PAY})
check("completed with order, no continue_url", b["status"] == "completed" and set(b["order"]) >= {"id", "permalink_url"} and "continue_url" not in b)
s, b = call("PUT", f"/checkout-sessions/{cid}", {"line_items": [{"item": {"id": "item_123"}, "quantity": 9}], "buyer": EMAIL})
check("completed immutable", b["status"] == "completed" and b["line_items"][0]["quantity"] == 2 and b["messages"][0]["type"] == "error")
s, b = call("POST", f"/checkout-sessions/{cid}/cancel")
check("cancel completed not allowed", b["status"] == "completed" and b["messages"][0]["type"] == "error")
s, b = call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "item_123"}, "quantity": 1}]})
s, b = call("POST", f"/checkout-sessions/{b['id']}/cancel")
check("cancel incomplete", b["status"] == "canceled" and "continue_url" not in b)
# escalation
s, b = call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "review"}, "quantity": 1}], "buyer": EMAIL})
check("requires_escalation has continue_url and requires_* message", b["status"] == "requires_escalation" and b["continue_url"] and any(m.get("severity") == "requires_buyer_review" for m in b["messages"]))
# async completion
A = biz(async_complete=True)
s, b = call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "item_123"}, "quantity": 1}], "buyer": EMAIL}, b=A)
aid = b["id"]
s, b = call("POST", f"/checkout-sessions/{aid}/complete", {"payment": PAY}, b=A)
check("complete_in_progress without order", b["status"] == "complete_in_progress" and "order" not in b)
s, b = call("PUT", f"/checkout-sessions/{aid}", {"line_items": [{"item": {"id": "item_123"}, "quantity": 5}], "buyer": EMAIL}, b=A)
check("update during in_progress unchanged + recoverable", b["status"] == "complete_in_progress" and b["line_items"][0]["quantity"] == 1 and any(m.get("severity") == "recoverable" for m in b["messages"]))
# eligibility
s, b = call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "item_123"}, "quantity": 1}], "buyer": EMAIL, "context": {"eligibility": ["com.other.thing"]}})
check("unrecognized claim warns, does not block", b["status"] == "ready_for_complete" and any(m["code"] == "eligibility_not_accepted" and m["type"] == "warning" for m in b["messages"]))
s, b = call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "item_123"}, "quantity": 1}], "buyer": EMAIL, "context": {"eligibility": ["org.example.student"]}})
s, b = call("POST", f"/checkout-sessions/{b['id']}/complete", {"payment": PAY})
check("unverified claim -> eligibility_invalid, not completed", b["status"] != "completed" and any(m["code"] == "eligibility_invalid" and m["severity"] == "recoverable" for m in b["messages"]))
# idempotency
HK = dict(H, **{"Idempotency-Key": "550e8400-e29b-41d4-a716-446655440000"})
body = {"line_items": [{"item": {"id": "item_123"}, "quantity": 1}]}
s1, r1 = call("POST", "/checkout-sessions", body, h=HK)
s2, r2 = call("POST", "/checkout-sessions", body, h=HK)
s3, r3 = call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "item_123"}, "quantity": 2}]}, h=HK)
check("idempotency cached / 409", r1["id"] == r2["id"] and s3 == 409)
print("ALL PASS" if ok else "SOME FAIL")
sys.exit(0 if ok else 1)

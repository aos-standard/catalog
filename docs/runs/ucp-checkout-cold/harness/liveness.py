"""Liveness: each mutant must change the reader's observable behaviour on direct probes (not the suite).
Usage: python3 -I -B liveness.py <reader_dir>"""
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ucp_checkout_business_v1 as U  # noqa: E402
import mutants  # noqa: E402

V = "2026-08-25"
CO, CART = "dev.ucp.shopping.checkout", "dev.ucp.shopping.cart"


def prof(caps, v=V):
    return {"ucp": {"version": v, "services": {}, "payment_handlers": {}, "capabilities": {c: [{"version": V}] for c in caps}}}


P = {"https://both.example/p": prof([CO, CART]), "https://co.example/p": prof([CO]),
     "https://future.example/p": prof([CO], "2099-01-01")}
CAT = {"a": {"title": "A", "price": 3500, "stock": 1000}, "b": {"title": "B", "price": 1500, "stock": 5},
       "gone": {"title": "Gone", "price": 1, "stock": 0},
       "rev": {"title": "Review", "price": 90000, "requires_buyer_review": True}}
PAY = {"payment": {"instruments": [{"id": "i1", "handler_id": "pay_1", "type": "card"}]}}
EMAIL = {"email": "x@example.com"}


def H(url="https://both.example/p", key=None):
    h = {"UCP-Agent": f'profile="{url}"'}
    if key:
        h["Idempotency-Key"] = key
    return h


def trace(mutant, async_complete=False):
    B = U.CommerceBusiness(CAT, lambda u: (u in P, json.dumps(P.get(u))), version=V,
                           recognized_claims={"org.example.student"}, async_complete=async_complete)
    if mutant:
        mutants.apply(B, mutant)
    out = []

    def call(m, p, body=None, h=None):
        s, _, b = B.handle(m, p, h or H(), json.dumps(body).encode() if body is not None else b"")
        out.append((m, p, s, b))
        return b
    L = [{"item": {"id": "a"}, "quantity": 1}]
    c = call("POST", "/checkout-sessions", {"line_items": L, "buyer": EMAIL})
    i = c["id"]
    call("GET", f"/checkout-sessions/{i}")
    call("PUT", f"/checkout-sessions/{i}", {"line_items": [{"id": c["line_items"][0]["id"], "item": {"id": "a"}, "quantity": 2}], "buyer": EMAIL})
    call("POST", f"/checkout-sessions/{i}/complete", PAY)
    call("GET", f"/checkout-sessions/{i}")
    call("POST", f"/checkout-sessions/{i}/complete", PAY)
    call("PUT", f"/checkout-sessions/{i}", {"line_items": [{"item": {"id": "a"}, "quantity": 5}], "buyer": EMAIL})
    call("POST", f"/checkout-sessions/{i}/cancel")
    c = call("POST", "/checkout-sessions", {"line_items": L})
    i = c["id"]
    call("POST", f"/checkout-sessions/{i}/cancel")
    call("PUT", f"/checkout-sessions/{i}", {"line_items": [{"item": {"id": "a"}, "quantity": 5}], "buyer": EMAIL})
    call("POST", f"/checkout-sessions/{i}/complete", PAY)
    call("POST", "/checkout-sessions", {"buyer": EMAIL})
    cart = call("POST", "/carts", {"line_items": [{"item": {"id": "b"}, "quantity": 2}], "buyer": EMAIL})
    call("POST", "/checkout-sessions", {"cart_id": cart["id"], "line_items": L})
    call("POST", "/checkout-sessions", {"cart_id": cart["id"]})
    call("POST", "/checkout-sessions", {"cart_id": cart["id"], "line_items": L}, H("https://co.example/p"))
    call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "rev"}, "quantity": 1}], "buyer": EMAIL})
    call("POST", "/checkout-sessions", {"line_items": L, "buyer": EMAIL, "context": {"eligibility": ["com.other.x"]}})
    c = call("POST", "/checkout-sessions", {"line_items": L, "buyer": EMAIL, "context": {"eligibility": ["org.example.student"]}})
    call("POST", f"/checkout-sessions/{c['id']}/complete", PAY)
    call("POST", "/checkout-sessions", {"line_items": L}, H(key="k1"))
    call("POST", "/checkout-sessions", {"line_items": L}, H(key="k1"))
    call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "a"}, "quantity": 3}]}, H(key="k1"))
    call("POST", "/checkout-sessions", {"line_items": [{"item": {"id": "gone"}, "quantity": 1}]})
    c = call("POST", "/checkout-sessions", {"line_items": L, "continue_url": "https://caller.example/x",
                                            "order": {"id": "o_caller", "permalink_url": "https://caller.example/o"}})
    call("GET", f"/checkout-sessions/{c['id']}")
    c = call("POST", "/checkout-sessions", {"line_items": L, "buyer": EMAIL})
    call("PUT", f"/checkout-sessions/{c['id']}", {"line_items": [{"id": c["line_items"][0]["id"], "item": {"id": "a"}, "quantity": 1}]})
    call("POST", "/checkout-sessions", {"line_items": L}, H("https://future.example/p"))
    if async_complete:
        c = call("POST", "/checkout-sessions", {"line_items": L, "buyer": EMAIL})
        call("POST", f"/checkout-sessions/{c['id']}/complete", PAY)
        call("PUT", f"/checkout-sessions/{c['id']}", {"line_items": [{"item": {"id": "a"}, "quantity": 4}], "buyer": EMAIL})
        call("GET", f"/checkout-sessions/{c['id']}")
    return out


base = {a: trace(None, a) for a in (False, True)}
dead = []
for name in mutants.RULES:
    live = any(trace(name, a) != base[a] for a in (False, True))
    print(("live " if live else "DEAD ") + name)
    if not live:
        dead.append(name)
print(f"{len(mutants.RULES) - len(dead)}/{len(mutants.RULES)} live")
sys.exit(1 if dead else 0)

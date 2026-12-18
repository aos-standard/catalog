"""Transcription of the conformance tests that touch the cart, run in-process against the frozen reader.

Transcribed from Universal-Commerce-Protocol/conformance (head pinned in ../PINS.txt), without running its code:
  shopping/cart/cart_test.py (7 tests) and shopping/rest/json_bodies_test.py::test_cart_refusal_body_is_json.
Framework behaviour transcribed: requires_capability (skip when the server profile lacks it), require_trigger
(skip when the fixtures lack the trigger), get_headers (UCP-Agent, idempotency-key, request-id, Content-Type),
create_cart / update_cart / get_cart / cancel_cart / convert_cart, line_item_bag, snapshot_differences (empties
left out), assert_response_status. Version gating: every cited rule is stated by 2026-08-25, so none is gated out.

Usage: python3 -I -B run_cart_tests.py <reader_dir> <fixtures_dir> <out.json> [--agent_profile_url URL] [--mutant NAME]
"""
import csv
import json
import sys
import uuid
from pathlib import Path

args = sys.argv[1:]
reader_dir, fixtures_dir, out_path = args[0], Path(args[1]), args[2]
opts = dict(zip(args[3::2], args[4::2]))
sys.path.insert(0, reader_dir)
import ucp_cart_business_v1 as U  # noqa: E402

VERSION = "2026-08-25"
AGENT_URL = opts.get("--agent_profile_url", "http://localhost:8285/profiles/agent.json")
SUITE_DIR = Path(__file__).resolve().parent.parent / "conformance"


class Skip(Exception):
    pass


class Fail(AssertionError):
    pass


def agent_profile():
    t = (SUITE_DIR / "shopping-agent-test.json").read_text(encoding="utf-8")
    t = t.replace("{webhook_port}", "8284").replace("{ucp_version}", VERSION)
    return json.loads(t)


def fetch_profile(url):
    if url == AGENT_URL:
        return True, json.dumps(agent_profile())
    return False, None


def catalog():
    stock = {r["product_id"]: int(r["quantity"]) for r in csv.DictReader(open(fixtures_dir / "inventory.csv"))}
    cat = {}
    for r in csv.DictReader(open(fixtures_dir / "products.csv")):
        cat[r["id"]] = {"title": r["title"], "price": int(r["price"]), "stock": stock.get(r["id"])}
    return cat


FIX = json.load(open(fixtures_dir / "test_fixtures.json"))["test_fixtures"]


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body
        self.content = b"" if body is None else json.dumps(body).encode()

    def json(self):
        return self._body


class Suite:
    def __init__(self, business):
        self.B = business
        st, _, prof = business.handle("GET", "/.well-known/ucp", {})
        self.server_profile = prof if st == 200 else None

    # framework/base_test.py get_headers -> _transport_headers
    def headers(self):
        return {"UCP-Agent": f'profile="{AGENT_URL}"', "idempotency-key": str(uuid.uuid4()),
                "request-id": str(uuid.uuid4()), "Content-Type": "application/json"}

    def call(self, method, path, body=None):
        raw = b"" if body is None else json.dumps(body).encode()
        st, _, b = self.B.handle(method, path, self.headers(), raw)
        return Resp(st, b)

    def assert_status(self, r, expected):
        expected = [expected] if isinstance(expected, int) else expected
        if r.status_code not in expected:
            raise Fail(f"Expected status {expected}, got {r.status_code}; body {r.json()!r}")

    def caps(self):
        return (self.server_profile or {}).get("ucp", {}).get("capabilities", {})

    def requires_capability(self, name):
        if self.server_profile is not None and name not in self.caps():
            raise Skip(f"capability: {name}")

    def extension_extends(self, ext, cap):
        for e in self.caps().get(ext, []):
            ex = e.get("extends")
            ex = [ex] if isinstance(ex, str) else (ex or [])
            if cap in ex:
                return True
        return False

    def advertises_embedded(self, body):
        u = body.get("ucp") if isinstance(body.get("ucp"), dict) else body
        for s in (u.get("services") or {}).get("dev.ucp.shopping", []):
            if isinstance(s, dict) and s.get("transport") == "embedded":
                return True
        return False

    # shopping/base.py helpers
    def create_cart(self, quantity=1, item_id=None, buyer=None, discounts=None):
        payload = {"line_items": [{"item": {"id": item_id or FIX["valid_item"]["sku"]}, "quantity": quantity}]}
        if buyer is not None:
            payload["buyer"] = buyer
        if discounts is not None:
            payload["discounts"] = discounts
        r = self.call("POST", "/carts", payload)
        self.assert_status(r, [200, 201])
        cart = r.json()
        if not cart.get("id"):
            raise Fail(f"the created cart has no id: {cart}")
        return cart

    def update_cart(self, cart_id, line_items):
        return self.call("PUT", f"/carts/{cart_id}", {"line_items": line_items})  # server implements 2026-08-25

    def get_cart(self, cart_id):
        return self.call("GET", f"/carts/{cart_id}")

    def cancel_cart(self, cart_id):
        return self.call("POST", f"/carts/{cart_id}/cancel", {})

    def convert_cart(self, cart_id, **payload):
        body = {"cart_id": cart_id, "line_items": []}
        body.update(payload)
        r = self.call("POST", "/checkout-sessions", body)
        self.assert_status(r, [200, 201])
        c = r.json()
        if not c.get("id"):
            raise Fail(f"the checkout created from cart {cart_id} has no id: {c}")
        return c


def line_item_bag(entity):
    totals = {}
    for line in entity.get("line_items") or []:
        if not isinstance(line, dict) or line.get("parent_id"):
            continue
        item = line.get("item")
        iid = item.get("id") if isinstance(item, dict) else None
        q = line.get("quantity")
        totals[iid] = totals.get(iid, 0) + (q if isinstance(q, int) and not isinstance(q, bool) else 0)
    return sorted(totals.items(), key=lambda p: (p[0] is None, str(p[0])))


def without_empties(v):
    if isinstance(v, dict):
        kept = {}
        for k, m in v.items():
            c = without_empties(m)
            if c is None or c == [] or c == {}:
                continue
            kept[k] = c
        return kept
    if isinstance(v, list):
        return [without_empties(m) for m in v]
    return v


def differences(e, a, path="$"):
    if isinstance(e, dict) and isinstance(a, dict):
        out = []
        for k in sorted(set(e) | set(a)):
            if k not in a:
                out.append(f"{path}.{k}: missing")
            elif k not in e:
                out.append(f"{path}.{k}: extra")
            else:
                out += differences(e[k], a[k], f"{path}.{k}")
        return out
    if isinstance(e, list) and isinstance(a, list):
        if len(e) != len(a):
            return [f"{path}: {len(a)} entries, expected {len(e)}"]
        return [x for i, (w, g) in enumerate(zip(e, a)) for x in differences(w, g, f"{path}[{i}]")]
    return [] if e == a else [f"{path}: {a!r} != {e!r}"]


CART = "dev.ucp.shopping.cart"
CART_BUYER = {"first_name": "Cart", "last_name": "Buyer", "email": "cart-buyer@example.com"}
PAYLOAD_BUYER = {"first_name": "Payload", "last_name": "Buyer", "email": "payload-buyer@example.com"}
CART_STATE = ("line_items", "currency", "totals", "buyer", "context", "discounts")


def t_conversion_line_items(s):
    sku = FIX["valid_item"]["sku"]
    cart = s.create_cart(quantity=2)
    bag = line_item_bag(cart)
    if not bag:
        raise Fail("precondition: non-empty line_items")
    conflicting = [{"item": {"id": sku}, "quantity": 9}]
    if bag == [(sku, 9)]:
        raise Fail("precondition: cart differs from payload")
    co = s.convert_cart(cart["id"], line_items=conflicting)
    if line_item_bag(co) != bag:
        raise Fail("checkout line items must come from the cart")


def t_conversion_buyer(s):
    cart = s.create_cart(buyer=CART_BUYER)
    cb = cart.get("buyer")
    if not isinstance(cb, dict) or cb.get("email") != CART_BUYER["email"]:
        raise Skip("not exercised: the cart does not carry the buyer")
    retained = {f: v for f, v in CART_BUYER.items() if cb.get(f) == v}
    co = s.convert_cart(cart["id"], buyer=PAYLOAD_BUYER)
    b = co.get("buyer")
    if not isinstance(b, dict):
        raise Fail("checkout buyer must be the cart's")
    for f, v in retained.items():
        if b.get(f) != v:
            raise Fail(f"checkout buyer.{f} must be the cart's")


def t_second_conversion(s):
    cart = s.create_cart()
    first = s.convert_cart(cart["id"])
    if not first.get("status") or first.get("status") in ("completed", "canceled"):
        raise Fail("precondition: incomplete checkout")
    second = s.convert_cart(cart["id"])
    if second["id"] != first["id"]:
        raise Fail("second conversion must return the existing checkout")


def t_action_non_blocking(s):
    if FIX.get("action_item_sku") is None:
        raise Skip("no trigger declared: action_item_sku")
    raise Fail("transcription does not cover a declared action_item_sku")


def t_cancel_state(s):
    cart = s.create_cart(quantity=3, buyer=CART_BUYER)
    r = s.get_cart(cart["id"])
    s.assert_status(r, 200)
    before = r.json()
    if not isinstance(before, dict) or before.get("id") != cart["id"] or not before.get("line_items"):
        raise Fail(f"precondition: Get Cart returns the cart: {before!r}")
    r = s.cancel_cart(cart["id"])
    s.assert_status(r, [200, 201])
    canceled = r.json()
    if canceled.get("id") != cart["id"]:
        raise Fail("cancel must return the canceled cart")
    d = differences(without_empties({k: before.get(k) for k in CART_STATE}),
                    without_empties({k: canceled.get(k) for k in CART_STATE}))
    if d:
        raise Fail("cancel must return the cart state before deletion: " + "; ".join(d))


def t_discount_carry_forward(s):
    s.requires_capability("dev.ucp.shopping.discount")
    for cap in (CART, "dev.ucp.shopping.checkout"):
        if s.server_profile is not None and not s.extension_extends("dev.ucp.shopping.discount", cap):
            raise Skip(f"capability: discount extending {cap}")
    raise Fail("transcription does not cover a discount-extended cart")


def t_embedded_delegate(s):
    if s.server_profile is not None and not s.advertises_embedded(s.server_profile):
        raise Skip("capability: dev.ucp.shopping (embedded transport)")
    raise Fail("transcription does not cover an embedded binding")


def t_refusal_body_json(s):
    r = s.call("GET", "/carts/ucp-conformance-no-such-resource")
    raw = r.content
    if not raw.strip():
        return
    try:
        parsed = json.loads(raw)
    except ValueError:
        raise Fail("refusal body is not JSON")
    if parsed is None:
        raise Fail("refusal body is JSON null")


TESTS = [
    ("cart_test.test_conversion_uses_cart_contents_over_payload", [CART], t_conversion_line_items),
    ("cart_test.test_conversion_uses_cart_buyer_over_payload", [CART], t_conversion_buyer),
    ("cart_test.test_second_conversion_returns_the_existing_checkout", [CART], t_second_conversion),
    ("cart_test.test_outstanding_action_does_not_block_unrelated_cart_update", [CART], t_action_non_blocking),
    ("cart_test.test_cancel_returns_the_cart_state_before_deletion", [CART], t_cancel_state),
    ("cart_test.test_cart_discount_codes_carry_forward_to_checkout", [CART], t_discount_carry_forward),
    ("cart_test.test_embedded_cart_response_includes_config_delegate", [CART], t_embedded_delegate),
    ("json_bodies_test.test_cart_refusal_body_is_json", [CART], t_refusal_body_json),
]


def run(make_business):
    results = {}
    for name, req, fn in TESTS:
        s = Suite(make_business())
        try:
            for c in req:
                s.requires_capability(c)
            fn(s)
            results[name] = {"outcome": "PASS"}
        except Skip as e:
            results[name] = {"outcome": "SKIP", "why": str(e)}
        except Fail as e:
            results[name] = {"outcome": "FAIL", "why": str(e)[:300]}
    return results


if __name__ == "__main__":
    mutant = opts.get("--mutant")
    if mutant:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import mutants as M
        make = lambda: M.make(mutant, U, catalog(), fetch_profile, VERSION)  # noqa: E731
    else:
        make = lambda: U.CartBusiness(catalog(), fetch_profile, version=VERSION)  # noqa: E731
    res = run(make)
    json.dump({"agent_profile_url": AGENT_URL, "mutant": mutant, "results": res}, open(out_path, "w"), indent=1)
    counts = {}
    for v in res.values():
        counts[v["outcome"]] = counts.get(v["outcome"], 0) + 1
    print(json.dumps(counts, sort_keys=True))
    for k, v in res.items():
        print(v["outcome"], k, "|", v.get("why", ""))

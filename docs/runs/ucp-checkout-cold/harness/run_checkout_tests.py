"""Transcription of the conformance checkout tests, run in-process against the frozen reader.

Transcribed from Universal-Commerce-Protocol/conformance 71c6aef (../PINS.txt), without running its code:
shopping/checkout/*_test.py (35 tests). Framework behaviour transcribed from framework/base_test.py and
shopping/base.py: requires_capability, get_headers, create_checkout_payload, create_checkout_session,
ensure_fulfillment_ready, ensure_buyer, checkout_update_payload, update_checkout_session, attempt_complete_checkout,
settle_completion (no sleeping), complete_checkout_session, assert_totals_consistent, assert_business_error,
error_messages, explains, placed_order, completion_problem, refusal_problem, unsupported_version_profile_url.
SDK model construction (checkout.Checkout(**data)) is transcribed as a check of the schema-required members.

Usage: python3 -I -B run_checkout_tests.py <reader_dir> <fixtures_dir> <out.json> [--agent_profile_url URL]
       [--mutant NAME] [--suite_dir DIR] [--gate_fulfillment 1] [--pr212 1]
"""
import copy
import csv
import json
import sys
import traceback
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

args = sys.argv[1:]
reader_dir, fixtures_dir, out_path = args[0], Path(args[1]), args[2]
opts = dict(zip(args[3::2], args[4::2]))
sys.path.insert(0, reader_dir)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ucp_checkout_business_v1 as U  # noqa: E402

VERSION = "2026-08-25"
AGENT_URL = opts.get("--agent_profile_url", "http://localhost:8285/profiles/agent.json")
# VARIANT, not the suite: --gate_fulfillment 1 calls ensure_fulfillment_ready only when the server advertises
# dev.ucp.shopping.fulfillment, as credential_response_test already does. Added after the single score.
GATE = opts.get("--gate_fulfillment") == "1"
# VARIANT: --pr212 1 transcribes conformance PR #212 (head 48c61cf, base 71c6aef) in shopping/base.py,
# credential_response_test.py and lifecycle_test.py. Added after the single score.
PR212 = opts.get("--pr212") == "1"
SUITE_DIR = Path(opts.get("--suite_dir", Path(__file__).resolve().parent.parent / "conformance"))
PROFILE_PATH, LEGACY_PROFILE_PATH = "/profiles/agent.json", "/profiles/shopping-agent.json"
UNSUPPORTED_PATH, UNSUPPORTED_VERSION = "/profiles/agent-unsupported-version.json", "2099-01-01"


class Skip(Exception):
    pass


class Fail(AssertionError):
    pass


def unsupported_version_profile_url():
    p = urlsplit(AGENT_URL)
    if p.query or p.fragment:
        return None
    for path in (PROFILE_PATH, LEGACY_PROFILE_PATH):
        if p.path.endswith(path):
            return urlunsplit(p._replace(path=p.path[: -len(path)] + UNSUPPORTED_PATH))
    return None


def agent_profile(version=VERSION):
    t = (SUITE_DIR / "shopping-agent-test.json").read_text(encoding="utf-8")
    return json.loads(t.replace("{webhook_port}", "8284").replace("{ucp_version}", version))


def fetch_profile(url):
    # The suite's profile server serves both profiles at the agent profile URL's address.
    if url == AGENT_URL:
        return True, json.dumps(agent_profile())
    if url == unsupported_version_profile_url():
        return True, json.dumps(agent_profile(UNSUPPORTED_VERSION))
    return False, None


def catalog():
    stock = {r["product_id"]: int(r["quantity"]) for r in csv.DictReader(open(fixtures_dir / "inventory.csv"))}
    return {r["id"]: {"title": r["title"], "price": int(r["price"]), "stock": stock.get(r["id"])}
            for r in csv.DictReader(open(fixtures_dir / "products.csv"))}


FIXCFG = json.load(open(fixtures_dir / "test_fixtures.json"))
FIX = FIXCFG["test_fixtures"]
INSTRUMENTS = list(csv.DictReader(open(fixtures_dir / "payment_instruments.csv")))
ADDRESSES = list(csv.DictReader(open(fixtures_dir / "addresses.csv")))


def make_business():
    handler_ids = sorted({r["handler_id"] for r in INSTRUMENTS})
    handlers = {"com.example.mock_payment": [{"id": h, "version": VERSION, "available_instruments": [{"type": "card"}],
                                              "config": {}} for h in handler_ids]}
    return U.CommerceBusiness(catalog(), fetch_profile, version=VERSION, payment_handlers=handlers)


# ---------------------------------------------------------------- shopping/base.py module helpers
def get_valid_payment_payload(instrument_id="instr_1", address_id="addr_1"):
    instr = next((pi for pi in INSTRUMENTS if pi["id"] == instrument_id), None) or {
        "id": "instr_1", "type": "card", "brand": "Visa", "last_digits": "1234", "token": "success_token",
        "handler_id": "mock_payment_handler"}
    addr = next((a for a in ADDRESSES if a["id"] == address_id), None) or {
        "street_address": "123 Main St", "city": "Anytown", "state": "CA", "postal_code": "12345", "country": "US"}
    billing = {"street_address": addr.get("street_address"), "address_locality": addr.get("city"),
               "address_region": addr.get("state"), "address_country": addr.get("country"),
               "postal_code": addr.get("postal_code")}
    return {"payment": {"instruments": [{
        "id": instr["id"], "handler_id": instr["handler_id"], "type": instr["type"],
        "display": {"brand": instr["brand"], "last_digits": instr["last_digits"]},
        "credential": {"type": "token", "token": instr["token"]}, "billing_address": billing}]},
        "risk_signals": {}}


def error_messages(body):
    if not isinstance(body, dict) or not isinstance(body.get("messages"), list):
        return []
    return [m for m in body["messages"] if isinstance(m, dict) and m.get("type") == "error"]


def message_text(m):
    c = m.get("content")
    if isinstance(c, dict):
        c = c.get("plain") or " ".join(str(v) for v in c.values())
    return f"{m.get('code') or ''} {c or ''}".casefold()


def explains(m, paths=(), codes=frozenset(), words=()):
    path = str(m.get("path") or "")
    if path and any(path == p or path.startswith((f"{p}.", f"{p}[")) for p in paths):
        return True
    if m.get("code") in codes:
        return True
    t = message_text(m)
    return any(w.casefold() in t for w in words)


def placed_order(body):
    if not isinstance(body, dict) or body.get("status") != "completed":
        return None
    o = body.get("order")
    return o if isinstance(o, dict) and o.get("id") else None


def completion_problem(body):
    if placed_order(body) is not None:
        return None
    if not isinstance(body, dict):
        return f"Complete Checkout returned no JSON object: {body!r}"
    return f"Complete Checkout returned status {body.get('status')!r} without an order; errors {error_messages(body)}"


def refusal_problem(body, operation, status=200):
    if not isinstance(body, dict):
        return f"{operation} answered HTTP {status} with no JSON object"
    if body.get("id") and (body.get("ucp") or {}).get("status") != "error":
        return None
    return f"{operation} answered HTTP {status} with an Error Response instead of the checkout: {error_messages(body)}"


CHECKOUT_REQUIRED = ("ucp", "id", "line_items", "status", "currency", "totals", "links")


def model(data):
    """checkout.Checkout(**data): the SDK model rejects a body missing a schema-required member."""
    if not isinstance(data, dict):
        raise Fail(f"Checkout model: not an object: {data!r}")
    missing = [k for k in CHECKOUT_REQUIRED if k not in data]
    if missing:
        raise Fail(f"Checkout model validation error: missing {missing}")
    return data


class Resp:
    def __init__(self, status, body, method):
        self.status_code, self._body, self.method = status, body, method
        self.text = "" if body is None else json.dumps(body)

    def json(self):
        if self._body is None:
            raise ValueError("no JSON body")
        return self._body


class T:
    """ShoppingIntegrationTestBase, as far as these tests use it."""

    DEFAULT_BUYER = {"email": "conformance-test-buyer@example.com", "first_name": "Conformance",
                     "last_name": "Test Buyer"}
    NON_COMPLETED = {"incomplete", "requires_escalation", "ready_for_complete", "complete_in_progress", "canceled"}

    def __init__(self, business):
        self.B = business
        self.ucp_version = VERSION
        st, _, prof = business.handle("GET", "/.well-known/ucp", {})
        self.server_profile = prof if st == 200 else None
        svc = [s for s in prof["ucp"]["services"]["dev.ucp.shopping"] if s.get("transport") == "rest"][0]
        self.endpoint = svc["endpoint"].rstrip("/")

    # framework
    def get_headers(self, idempotency_key=None, request_id=None, custom_profile_url=None):
        return {"UCP-Agent": f'profile="{custom_profile_url or AGENT_URL}"',
                "idempotency-key": idempotency_key or str(uuid.uuid4()),
                "request-id": request_id or str(uuid.uuid4()), "Content-Type": "application/json"}

    def url(self, path):
        return self.endpoint + "/" + path.lstrip("/")

    def request(self, method, url, json_body=None, headers=None):
        assert url.startswith(self.endpoint)
        path = url[len(self.endpoint):]
        raw = b"" if json_body is None else json.dumps(json_body).encode()
        st, _, b = self.B.handle(method, path, headers if headers is not None else self.get_headers(), raw)
        return Resp(st, b, method)

    def get(self, path, headers=None):
        return self.request("GET", self.url(path), None, headers)

    def post(self, path, body=None, headers=None):
        return self.request("POST", self.url(path), body, headers)

    def put(self, path, body, headers=None):
        return self.request("PUT", self.url(path), body, headers)

    def assert_status(self, r, expected):
        expected = [expected] if isinstance(expected, int) else expected
        if r.status_code not in expected:
            raise Fail(f"Expected status {expected}, got {r.status_code}; body {r.text[:300]}")

    def check(self, cond, msg):
        if not cond:
            raise Fail(msg)

    def caps(self):
        return (self.server_profile or {}).get("ucp", {}).get("capabilities", {})

    def requires_capability(self, name):
        if self.server_profile is not None and name not in self.caps():
            raise Skip(f"capability: {name}")

    def supports_capability(self, name):
        return name in self.caps()

    def advertises_fulfillment(self):  # PR #212
        return self.server_profile is None or self.supports_capability("dev.ucp.shopping.fulfillment")

    # shopping/base.py
    def get_test_destination(self):
        dest = dict(FIXCFG.get("shipping_locations", {}).get("domestic_destination", {}) or {})
        if not dest:
            dest = {"street": "123 Market St", "city": "San Francisco", "state": "CA", "postal_code": "94105",
                    "country": "US"}
        dest.setdefault("address_country", dest.get("country", "US"))
        dest.setdefault("postal_code", dest.get("postal_code", "94105"))

        def first(*ks):
            return next((dest[k] for k in ks if dest.get(k) is not None), None)
        loc, reg = first("address_locality", "locality", "city"), first("address_region", "region", "state")
        dest["address_locality"] = loc if loc is not None else "San Francisco"
        dest["address_region"] = reg if reg is not None else "CA"
        dest.setdefault("street_address", dest.get("street", "123 Market St"))
        return dest

    def get_test_sku(self):
        return str(FIX["valid_item"]["sku"])

    def get_test_price(self):
        v = FIX["valid_item"]["expected_price"]
        return int(round(v * 100)) if isinstance(v, (int, float)) else int(v)

    def create_checkout_payload(self, quantity=1, item_id=None, buyer=None, include_fulfillment=None, context=None):
        if include_fulfillment is None:
            include_fulfillment = self.advertises_fulfillment() if PR212 else True
        item_id = item_id or self.get_test_sku()
        handlers = [{"id": "google_pay", "name": "google.pay", "version": self.ucp_version,
                     "spec": "https://example.com/spec", "config_schema": "https://example.com/schema",
                     "instrument_schemas": ["https://example.com/instrument_schema"], "config": {}}]
        p = {"line_items": [{"item": {"id": item_id}, "quantity": quantity}],
             "payment": {"instruments": [], "handlers": handlers}}
        if buyer is not None:
            p["buyer"] = dict(buyer)
        if include_fulfillment:
            d = self.get_test_destination()
            dest = {"id": "dest_1", "type": "shipping_address",
                    "address_country": d.get("address_country", d.get("country", "US")),
                    "postal_code": d.get("postal_code", "94105"),
                    "address_locality": d["address_locality"], "address_region": d["address_region"],
                    "street_address": d.get("street_address", d.get("street"))}
            p["fulfillment"] = {"methods": [{"type": "shipping", "destinations": [dest],
                                             "selected_destination_id": "dest_1"}]}
        if context is not None:
            p["context"] = context
        return p

    def checkout_from(self, r, operation):
        try:
            body = r.json()
        except ValueError:
            body = r.text
        prob = refusal_problem(body, operation, r.status_code)
        if prob:
            raise Fail(prob)
        return body

    def create_checkout_session(self, quantity=1, item_id=None, buyer=None, select_fulfillment=True, headers=None,
                                context=None):
        if PR212:
            select_fulfillment = select_fulfillment and self.advertises_fulfillment()
        payload = self.create_checkout_payload(quantity, item_id, buyer, select_fulfillment, context)
        h = self.get_headers()
        if headers:
            h.update(headers)
        r = self.post("/checkout-sessions", payload, h)
        self.assert_status(r, [200, 201])
        data = self.checkout_from(r, "Create Checkout")
        if select_fulfillment and (not GATE or self.supports_capability("dev.ucp.shopping.fulfillment")):
            data = self.ensure_fulfillment_ready(data["id"], context=context)
        return data

    def ensure_fulfillment_ready(self, checkout_id, context=None):
        r = self.get(f"/checkout-sessions/{checkout_id}")
        self.assert_status(r, 200)
        data = self.checkout_from(r, "Get Checkout")
        if PR212 and not self.advertises_fulfillment():
            return data

        def is_ready(d):
            if not d.get("fulfillment") or not d["fulfillment"].get("methods"):
                return False
            m = d["fulfillment"]["methods"][0]
            if not m.get("selected_destination_id"):
                return False
            return m.get("groups") and m["groups"][0].get("selected_option_id")
        if is_ready(data):
            return data
        obj = model(data)
        has_dest = data.get("fulfillment") and data["fulfillment"].get("methods") and \
            data["fulfillment"]["methods"][0].get("destinations")
        if not has_dest:
            d = self.get_test_destination()
            address = {"id": "dest_default", "type": "shipping_address", "street_address": d["street_address"],
                       "address_locality": d["address_locality"], "address_region": d["address_region"],
                       "postal_code": d["postal_code"], "address_country": d["address_country"]}
            methods = (data.get("fulfillment") or {}).get("methods") or [{}]
            m = methods[0]
            mp = {"id": m.get("id") or "method_1", "type": "shipping",
                  "line_item_ids": m.get("line_item_ids") or [li["id"] for li in obj["line_items"]],
                  "destinations": [address], "selected_destination_id": "dest_default"}
            data = self.update_checkout_session(obj, fulfillment={"methods": [mp]}, context=context)
            obj = model(data)
        try:
            m = data["fulfillment"]["methods"][0]
        except (KeyError, TypeError, IndexError) as e:
            raise Fail(f"ensure_fulfillment_ready: {type(e).__name__} {e!s} reading "
                       "checkout['fulfillment']['methods'][0] (the response has no fulfillment)")
        if not m.get("selected_destination_id") and m.get("destinations"):
            mp = dict(m)
            mp["selected_destination_id"] = m["destinations"][0]["id"]
            data = self.update_checkout_session(obj, fulfillment={"methods": [mp]}, context=context)
            obj = model(data)
        m = data["fulfillment"]["methods"][0]
        if not any(g.get("selected_option_id") for g in (m.get("groups") or [])) and \
                (m.get("groups") and m["groups"][0].get("options")):
            mp = copy.deepcopy(m)
            mp["groups"][0]["selected_option_id"] = m["groups"][0]["options"][0]["id"]
            data = self.update_checkout_session(obj, fulfillment={"methods": [mp]}, context=context)
        return data

    def checkout_update_payload(self, obj, line_items=None, payment=None, buyer=None, fulfillment=None,
                                discounts=None, platform=None, context=None):
        def strip(v):
            if isinstance(v, dict):
                return {k: strip(x) for k, x in v.items() if x is not None}
            if isinstance(v, list):
                return [strip(x) for x in v]
            return v
        buyer = buyer if buyer is not None else obj.get("buyer")
        fulfillment = fulfillment if fulfillment is not None else obj.get("fulfillment")
        discounts = discounts if discounts is not None else obj.get("discounts")
        platform = platform if platform is not None else obj.get("platform")
        context = context if context is not None else obj.get("context")
        if line_items is None:
            line_items = [{"id": li["id"], "item": {"id": li["item"]["id"]}, "quantity": li["quantity"],
                           "parent_id": li.get("parent_id")} for li in obj["line_items"]]
        if payment is None and obj.get("payment"):
            payment = {"instruments": list(obj["payment"].get("instruments") or [])}
        if isinstance(fulfillment, dict):
            for m in fulfillment.get("methods", []):
                for d in (m.get("destinations") or []) if isinstance(m, dict) else []:
                    if isinstance(d, dict) and "type" not in d:
                        d["type"] = "shipping_address"
        return strip({"id": obj["id"], "currency": obj.get("currency"), "line_items": copy.deepcopy(line_items),
                      "payment": payment, "buyer": buyer, "fulfillment": fulfillment, "discounts": discounts,
                      "platform": platform, "context": context})

    def update_checkout_session(self, obj, line_items=None, payment=None, buyer=None, fulfillment=None,
                                discounts=None, platform=None, context=None, headers=None):
        h = self.get_headers()
        if headers:
            h.update(headers)
        r = self.put(f"/checkout-sessions/{obj['id']}", self.checkout_update_payload(
            obj, line_items, payment, buyer, fulfillment, discounts, platform, context), h)
        self.assert_status(r, 200)
        return self.checkout_from(r, "Update Checkout")

    def attempt_complete_checkout(self, checkout_id, payment_payload=None):
        return self.post(f"/checkout-sessions/{checkout_id}/complete", payment_payload or get_valid_payment_payload())

    def ensure_buyer(self, data, buyer=None, context=None):
        cur = data.get("buyer") or {}
        if buyer is None:
            if cur.get("email"):
                return data
            buyer = self.DEFAULT_BUYER
        return self.update_checkout_session(model(data), buyer=buyer, context=context)

    def settle_completion(self, checkout_id, body, read_response=None):
        for _ in range(10):
            if body.get("status") != "complete_in_progress":
                break
            r = self.get(f"/checkout-sessions/{checkout_id}")
            if read_response is None:
                self.assert_status(r, 200)
                body = r.json()
            else:
                body = read_response(r)
        return body

    def complete_checkout_session(self, checkout_id, payment_payload=None, buyer=None, context=None):
        if not GATE or self.supports_capability("dev.ucp.shopping.fulfillment"):
            data = self.ensure_fulfillment_ready(checkout_id, context=context)
        else:
            data = self.checkout_from(self.get(f"/checkout-sessions/{checkout_id}"), "Get Checkout")
        data = self.ensure_buyer(data, buyer, context=context)
        r = self.attempt_complete_checkout(checkout_id, payment_payload)
        self.assert_status(r, 200)
        body = self.settle_completion(checkout_id, r.json())
        prob = completion_problem(body)
        if prob is not None:
            raise Fail(prob)
        return body

    def assert_totals_consistent(self, obj, expected_subtotal):
        totals = obj["totals"]
        sub = next((t["amount"] for t in totals if t["type"] == "subtotal"), 0)
        tot = [t for t in totals if t["type"] == "total"]
        self.check(len(tot) == 1, f"Exactly one total entry must be present, got {totals}")
        self.check(sub == expected_subtotal, f"Subtotal mismatch: expected {expected_subtotal}, got {sub}")
        calc = sum(t["amount"] for t in totals if t["type"] != "total")
        self.check(tot[0]["amount"] == calc, f"Total math mismatch: {totals}")

    def _error_envelope(self, errors):
        for m in errors:
            for f in ("type", "code", "content", "severity"):
                self.check(m.get(f), f"Error message missing required field '{f}': {m}")

    def assert_business_error(self, r, about, paths=(), codes=frozenset(), words=(), terminal=None):
        if 400 <= r.status_code < 500:
            try:
                data = r.json()
            except ValueError:
                data = None
            if isinstance(data, dict) and isinstance(data.get("messages"), list):
                errs = error_messages(data)
                self.check(errs, f"4xx Error Response ({about}) without error messages")
                self._error_envelope(errs)
                self.check(any(explains(m, paths, codes, words) for m in errs), f"4xx not about {about}")
                return
            if isinstance(data, dict) and ("code" in data or "content" in data):
                self.check(explains(data, paths, codes, words), f"4xx protocol error not about {about}: {r.text}")
                return
            text = str(data.get("detail")).casefold() if isinstance(data, dict) and data.get("detail") is not None \
                else ("" if isinstance(data, dict) else r.text.casefold())
            self.check(any(w.casefold() in text for w in words), f"4xx body does not describe {about}: {r.text}")
            return
        self.assert_status(r, [200, 201])
        try:
            data = r.json()
        except ValueError:
            data = None
        self.check(isinstance(data, dict), f"A refusal ({about}) must return a JSON object")
        errs = error_messages(data)
        self.check(errs, f"A refusal ({about}) must carry an error message; got {r.text[:300]}")
        self._error_envelope(errs)
        self.check(any(explains(m, paths, codes, words) for m in errs),
                   f"Expected an error message about {about}; got {errs}")
        u = data.get("ucp") or {}
        if data.get("id") is None:
            self.check(u.get("status") == "error", "Expected ucp.status 'error' on a resourceless refusal")
            return
        self.check(u.get("status", "success") == "success", "resource-bearing refusal must not set ucp.status error")
        if terminal is not None:
            self.check(data.get("status") == terminal, f"refusal on a {terminal} session changed status "
                                                       f"{data.get('status')!r}")
            if terminal == "canceled":
                self.check(data.get("order") is None, "canceled refusal carries an order")
            return
        self.check(data.get("status") in self.NON_COMPLETED, f"in-band refusal with status {data.get('status')!r}")
        self.check(data.get("order") is None, "in-band refusal carries an order")


# ---------------------------------------------------------------- tests
TERMINAL_WORDS = ("completed", "canceled", "cancelled", "cannot complete", "cannot cancel", "cannot update", "closed",
                  "immutable", "not allowed", "not editable", "not found", "modifiable", "modified", "expired")
TERMINAL_CODES = frozenset({"invalid_parameter", "invalid_state", "not_allowed", "not_found", "conflict",
                            "already_completed", "already_canceled", "checkout_completed", "checkout_canceled"})
CANCEL_COMPLETED_WORDS = ("completed", "cannot cancel", "not allowed", "immutable", "closed", "modifiable", "modified")
CANCEL_COMPLETED_CODES = frozenset({"not_allowed", "invalid_state", "invalid_parameter", "conflict",
                                    "already_completed", "checkout_completed"})
CO = "dev.ucp.shopping.checkout"
TESTS = []


def test(cls_caps=(CO,)):
    def deco(fn):
        TESTS.append((fn.__name__, cls_caps, fn))
        return fn
    return deco


def json_object(r):
    if r.status_code != 200:
        return None
    try:
        b = r.json()
    except ValueError:
        return None
    return b if isinstance(b, dict) else None


# lifecycle_test.py
@test()
def lifecycle__test_create_checkout(t):
    t.check(model(t.create_checkout_session())["id"], "Created checkout missing ID")


@test()
def lifecycle__test_get_checkout(t):
    cid = model(t.create_checkout_session())["id"]
    r = t.get(f"/checkout-sessions/{cid}")
    t.assert_status(r, 200)
    t.check(model(r.json())["id"] == cid, "Get checkout returned wrong ID")


@test()
def lifecycle__test_update_checkout(t):
    obj = model(t.create_checkout_session())
    li = {"id": obj["line_items"][0]["id"], "item": {"id": obj["line_items"][0]["item"]["id"]}, "quantity": 2}
    buyer = {"email": "update-checkout-buyer@example.com", "first_name": "Jane", "last_name": "Doe",
             "phone_number": "+15555555556"}
    dest = {"id": "dest_2", "address_country": "US", "postal_code": "90210", "address_locality": "Beverly Hills",
            "address_region": "CA", "street_address": "456 Elm St"}
    fu = None
    if not PR212 or t.advertises_fulfillment():
        em = obj["fulfillment"]["methods"][0]
        eg = em["groups"][0]
        mu = {"id": em["id"], "type": "shipping", "destinations": [dest], "selected_destination_id": "dest_2",
              "line_item_ids": [x["id"] for x in obj["line_items"]],
              "groups": [{"id": eg["id"], "selected_option_id": eg["selected_option_id"],
                          "line_item_ids": eg["line_item_ids"]}]}
        fu = {"methods": [mu]}
    r = t.put(f"/checkout-sessions/{obj['id']}", t.checkout_update_payload(obj, line_items=[li], buyer=buyer,
                                                                            fulfillment=fu))
    t.assert_status(r, 200)
    j = r.json()
    t.check((j.get("buyer") or {}).get("email") == buyer["email"], "buyer email")
    t.check((j.get("buyer") or {}).get("first_name") == "Jane", "buyer first_name")
    t.check((j.get("buyer") or {}).get("last_name") == "Doe", "buyer last_name")
    if PR212 and not t.advertises_fulfillment():
        return
    fr = j.get("fulfillment", {})
    t.check(fr, "Fulfillment missing in response")
    t.check(fr.get("methods", [{}])[0].get("selected_destination_id") == "dest_2", "selected_destination_id")


@test()
def lifecycle__test_cancel_checkout(t):
    cid = model(t.create_checkout_session())["id"]
    r = t.post(f"/checkout-sessions/{cid}/cancel")
    t.assert_status(r, 200)
    t.check(model(r.json())["status"] == "canceled", "status not canceled")


@test()
def lifecycle__test_complete_checkout(t):
    cid = model(t.create_checkout_session(buyer=T.DEFAULT_BUYER))["id"]
    r = t.post(f"/checkout-sessions/{cid}/complete", get_valid_payment_payload())
    t.assert_status(r, 200)
    c = model(r.json())
    t.check(c["status"] == "completed", f"status {c['status']!r}")
    t.check(c.get("order") and c["order"].get("id") and c["order"].get("permalink_url"), "order id/permalink")


@test()
def lifecycle__test_get_checkout_after_lost_complete_response(t):
    data = t.create_checkout_session(buyer=T.DEFAULT_BUYER)
    cid = data["id"]
    original_r = t.attempt_complete_checkout(cid)  # the response is "lost" but kept by the test
    recovered = t.get(f"/checkout-sessions/{cid}")
    t.assert_status(original_r, 200)
    original = original_r.json()
    if original.get("status") == "complete_in_progress":
        raise Skip("requires synchronous Complete Checkout")
    t.check(original.get("status") == "completed", completion_problem(original))
    oid = (original.get("order") or {}).get("id")
    t.check(oid, "Complete response is missing order.id")
    t.assert_status(recovered, 200)
    d = recovered.json()
    t.check(d.get("id") == cid and d.get("status") == "completed", "Get after complete")
    t.check((d.get("order") or {}).get("id") == oid, "Get Checkout did not recover the original order ID")


@test()
def lifecycle__test_ready_for_complete_has_no_outstanding_action(t):
    cid = t.create_checkout_session(buyer=T.DEFAULT_BUYER)["id"]
    r = t.get(f"/checkout-sessions/{cid}")
    t.assert_status(r, 200)
    d = r.json()
    if d.get("status") != "ready_for_complete":
        raise Skip(f"status {d.get('status')!r}")
    t.check(not d.get("actions"), "ready_for_complete with outstanding Actions")


def _cancel(t, cid):
    r = t.post(f"/checkout-sessions/{cid}/cancel")
    t.assert_status(r, 200)
    t.check(r.json().get("status") == "canceled", "the test needs a canceled session")
    return r


def _complete(t, cid):
    r = t.attempt_complete_checkout(cid)
    t.assert_status(r, 200)
    body = t.settle_completion(cid, r.json())
    p = completion_problem(body)
    if p is not None:
        raise Fail(p)
    return body


@test()
def lifecycle__test_repeated_cancel(t):
    cid = model(t.create_checkout_session())["id"]
    _cancel(t, cid)
    r = t.post(f"/checkout-sessions/{cid}/cancel")
    t.check(r.status_code < 500, "server error")
    body = json_object(r)
    if body is not None and body.get("id") is not None and not error_messages(body):
        model(body)
        t.check(body["id"] == cid and body["status"] == "canceled", "repeated cancel")
        return
    t.assert_business_error(r, "cancelling a canceled session", ("$.status",), TERMINAL_CODES, TERMINAL_WORDS,
                            "canceled")


@test()
def lifecycle__test_cannot_update_canceled_checkout(t):
    obj = model(t.create_checkout_session())
    _cancel(t, obj["id"])
    r = t.put(f"/checkout-sessions/{obj['id']}", t.checkout_update_payload(obj, line_items=[
        {"id": li["id"], "item": {"id": li["item"]["id"]}, "quantity": 2} for li in obj["line_items"]]))
    t.assert_business_error(r, "updating a canceled session", ("$.status",), TERMINAL_CODES, TERMINAL_WORDS,
                            "canceled")


@test()
def lifecycle__test_cannot_complete_canceled_checkout(t):
    cid = model(t.create_checkout_session(buyer=T.DEFAULT_BUYER))["id"]
    _cancel(t, cid)
    r = t.attempt_complete_checkout(cid)
    t.assert_business_error(r, "completing a canceled session", ("$.status",), TERMINAL_CODES, TERMINAL_WORDS,
                            "canceled")


@test()
def lifecycle__test_complete_is_idempotent(t):
    cid = model(t.create_checkout_session(buyer=T.DEFAULT_BUYER))["id"]
    completed = _complete(t, cid)
    r = t.attempt_complete_checkout(cid)
    body = json_object(r)
    again = placed_order(body) if body is not None else None
    if again is not None:
        t.check(again["id"] == completed["order"]["id"], "A second completion placed another order")
        if not error_messages(body):
            return
    t.assert_business_error(r, "completing a completed session again", ("$.status",), TERMINAL_CODES,
                            TERMINAL_WORDS, "completed")


@test()
def lifecycle__test_cannot_update_completed_checkout(t):
    obj = model(t.create_checkout_session(buyer=T.DEFAULT_BUYER))
    _complete(t, obj["id"])
    r = t.put(f"/checkout-sessions/{obj['id']}", t.checkout_update_payload(obj, line_items=[
        {"id": li["id"], "item": {"id": li["item"]["id"]}, "quantity": 2} for li in obj["line_items"]]))
    t.assert_business_error(r, "updating a completed session", ("$.status",), TERMINAL_CODES, TERMINAL_WORDS,
                            "completed")


@test()
def lifecycle__test_cannot_cancel_completed_checkout(t):
    cid = model(t.create_checkout_session(buyer=T.DEFAULT_BUYER))["id"]
    _complete(t, cid)
    r = t.post(f"/checkout-sessions/{cid}/cancel")
    t.assert_business_error(r, "cancelling a completed session", ("$.status",), CANCEL_COMPLETED_CODES,
                            CANCEL_COMPLETED_WORDS, "completed")


# business_logic_test.py
@test()
def business_logic__test_totals_calculation_on_create(t):
    price = t.get_test_price()
    obj = model(t.create_checkout_session(select_fulfillment=False))
    li = obj["line_items"][0]
    sub = next((x["amount"] for x in li["totals"] if x["type"] == "subtotal"), 0)
    tot = next((x["amount"] for x in li["totals"] if x["type"] == "total"), 0)
    t.check(sub == price and tot == price, f"line totals {li['totals']} vs {price}")
    t.assert_totals_consistent(obj, price)


@test()
def business_logic__test_totals_recalculation_on_update(t):
    obj = model(t.create_checkout_session(select_fulfillment=False))
    price = t.get_test_price()
    li = {"id": obj["line_items"][0]["id"], "item": {"id": obj["line_items"][0]["item"]["id"]}, "quantity": 2}
    r = t.put(f"/checkout-sessions/{obj['id']}", t.checkout_update_payload(obj, line_items=[li]))
    t.assert_status(r, 200)
    t.assert_totals_consistent(model(r.json()), price * 2)


@test((CO, "dev.ucp.shopping.buyer_consent"))
def business_logic__test_buyer_consent(t):
    raise Fail("not reached unless buyer_consent is advertised")


@test()
def business_logic__test_buyer_info_persistence(t):
    obj = model(t.create_checkout_session(select_fulfillment=False))
    r = t.put(f"/checkout-sessions/{obj['id']}", t.checkout_update_payload(
        obj, buyer={"email": "test@example.com", "first_name": "Test", "last_name": "User"}))
    t.assert_status(r, 200)
    c = model(t.get(f"/checkout-sessions/{obj['id']}").json())
    t.check(c.get("buyer"), "Buyer info missing")
    t.check(c["buyer"].get("email") == "test@example.com" and c["buyer"].get("first_name") == "Test", "buyer")


# buyer_consent_test.py
@test(("dev.ucp.shopping.buyer_consent",))
def buyer_consent__test_unadvertised_consent_entries_are_ignored(t):
    raise Fail("not reached unless buyer_consent is advertised")


# credential_response_test.py (no class-level capability)
@test(())
def credential_response__test_checkout_responses_do_not_echo_credentials(t):
    if not any(r.get("id") == "instr_1" and r.get("handler_id") and r.get("token") for r in INSTRUMENTS):
        raise Skip("no instr_1 row")

    def read(resp):
        op = "Complete Checkout" if resp.method == "POST" else "Get Checkout"
        try:
            body = resp.json()
        except ValueError:
            raise Fail(f"{op} non-JSON")
        t.check(isinstance(body, dict), f"{op} non-object")
        p = body.get("payment")
        if p is not None:
            t.check(isinstance(p, dict), f"{op} non-object payment")
            ins = p.get("instruments", [])
            t.check(isinstance(ins, list), f"{op} non-array instruments")
            for i, x in enumerate(ins):
                t.check(isinstance(x, dict), f"{op} non-object instrument")
                t.check(x.get("credential") is None, f"{op} exposes payment.instruments[{i}].credential")
        t.check(resp.status_code == 200, f"{op} returned HTTP {resp.status_code}")
        return body
    created = t.create_checkout_session(buyer=T.DEFAULT_BUYER, select_fulfillment=False)
    cid = created["id"]
    if t.advertises_fulfillment():  # identical before and after PR #212
        created = t.ensure_fulfillment_ready(cid)
    t.ensure_buyer(created)
    settled = t.settle_completion(cid, read(t.attempt_complete_checkout(cid, get_valid_payment_payload())), read)
    if settled.get("status") == "complete_in_progress":
        raise Skip("still processing")
    c = read(t.get(f"/checkout-sessions/{cid}"))
    t.check(c.get("id") == cid, "Get Checkout returned a different checkout")
    if not (placed_order(settled) or placed_order(c)):
        raise Skip("no completed order")


# eligibility_test.py
@test()
def eligibility__test_unrecognized_eligibility_claim_does_not_block_the_checkout(t):
    claim = {"eligibility": ["com.example.ucp_conformance_unknown_benefit"]}
    created = t.create_checkout_session(buyer=T.DEFAULT_BUYER, context=claim)
    t.complete_checkout_session(created["id"], context=claim)


# escalation_test.py
@test()
def escalation__test_requires_escalation_carries_continue_url_and_buyer_message(t):
    def bodies(r):
        if r.status_code >= 300:
            return []
        try:
            b = r.json()
        except ValueError:
            return []
        return [b] if isinstance(b, dict) and "status" in b else []
    created = t.create_checkout_session(select_fulfillment=False)
    cid = created["id"]
    obs = [("create", created)]
    obs += [("get", b) for b in bodies(t.get(f"/checkout-sessions/{cid}"))]
    obs += [("complete", b) for b in bodies(t.post(f"/checkout-sessions/{cid}/complete",
                                                     get_valid_payment_payload()))]
    obs += [("get after complete", b) for b in bodies(t.get(f"/checkout-sessions/{cid}"))]
    esc = [(s, b) for s, b in obs if b.get("status") == "requires_escalation"]
    if not esc:
        raise Skip(f"no requires_escalation: {[(s, b.get('status')) for s, b in obs]}")
    for step, b in esc:
        u = b.get("continue_url")
        t.check(isinstance(u, str) and urlsplit(u).scheme == "https" and urlsplit(u).hostname, f"{step} continue_url")
        sev = {m.get("severity") for m in (b.get("messages") or []) if isinstance(m, dict) and m.get("type") == "error"}
        t.check(sev & {"requires_buyer_input", "requires_buyer_review"}, f"{step} no requires_buyer_* message")


# field_ownership_test.py
CALLER = {"continue_url": "https://caller.example/attacker-chosen", "expires_at": "2099-01-01T00:00:00Z",
          "messages": [{"type": "info", "code": "custom", "content": "caller supplied text"}],
          "order": {"id": "order_caller_chosen", "checkout_session_id": "not-a-real-session",
                    "permalink_url": "https://caller.example/order"}}


def _post_with_caller(t):
    p = t.create_checkout_payload()
    p.update(copy.deepcopy(CALLER))
    r = t.post("/checkout-sessions", p)
    t.assert_status(r, [200, 201])
    return t.checkout_from(r, "Create Checkout")


def _caller_absent(t, d, where):
    t.check(d.get("continue_url") != CALLER["continue_url"], f"continue_url adopted in {where}")
    t.check(d.get("expires_at") != CALLER["expires_at"], f"expires_at adopted in {where}")
    t.check("caller supplied text" not in [m.get("content") for m in (d.get("messages") or [])], f"messages {where}")
    t.check((d.get("order") or {}).get("id") != CALLER["order"]["id"], f"order adopted in {where}")


@test()
def field_ownership__test_create_does_not_adopt_caller_supplied_omit_members(t):
    _caller_absent(t, _post_with_caller(t), "the create response")


@test()
def field_ownership__test_create_does_not_persist_caller_supplied_omit_members(t):
    created = _post_with_caller(t)
    r = t.get(f"/checkout-sessions/{created['id']}")
    t.assert_status(r, 200)
    _caller_absent(t, t.checkout_from(r, "Get Checkout"), "the stored checkout")


@test()
def field_ownership__test_create_without_omit_members_is_unaffected(t):
    t.check(t.create_checkout_session(select_fulfillment=False).get("id"), "Created checkout missing ID")


# idempotency_test.py
@test()
def idempotency__test_idempotency_create(t):
    h = t.get_headers(idempotency_key=str(uuid.uuid4()))
    p = t.create_checkout_payload()
    r1 = t.post("/checkout-sessions", p, h)
    t.assert_status(r1, [200, 201])
    r2 = t.post("/checkout-sessions", p, h)
    t.check(r2.status_code == r1.status_code and r2.json() == r1.json(), "Idempotency create mismatch")
    p3 = copy.deepcopy(p)
    p3["line_items"][0]["quantity"] += 1
    t.assert_status(t.post("/checkout-sessions", p3, h), 409)


@test()
def idempotency__test_idempotency_update(t):
    obj = model(t.create_checkout_session())
    h = t.get_headers(idempotency_key=str(uuid.uuid4()))
    up = t.checkout_update_payload(obj, line_items=[{"id": li["id"], "item": {"id": li["item"]["id"]}, "quantity": 2}
                                                    for li in obj["line_items"]])
    r1 = t.put(f"/checkout-sessions/{obj['id']}", up, h)
    t.assert_status(r1, 200)
    r2 = t.put(f"/checkout-sessions/{obj['id']}", up, h)
    t.check(r2.status_code == 200 and r2.json() == r1.json(), "Idempotency update mismatch")
    conflict = dict(up)  # update_payload.copy(): shallow, so line_items is shared
    conflict["line_items"][0]["quantity"] = 3
    t.assert_status(t.put(f"/checkout-sessions/{obj['id']}", conflict, h), 409)
    r4 = t.get(f"/checkout-sessions/{obj['id']}")
    t.assert_status(r4, 200)
    first, after = r1.json(), r4.json()
    t.check([x.get("quantity") for x in after.get("line_items", [])] ==
            [x.get("quantity") for x in first.get("line_items", [])], "409 changed quantities")
    t.check(after.get("totals") == first.get("totals"), "409 changed totals")


@test()
def idempotency__test_idempotency_complete(t):
    cid = model(t.create_checkout_session(buyer=T.DEFAULT_BUYER))["id"]
    h = t.get_headers(idempotency_key=str(uuid.uuid4()))
    p = get_valid_payment_payload()
    r1 = t.post(f"/checkout-sessions/{cid}/complete", p, h)
    t.assert_status(r1, 200)
    first = t.settle_completion(cid, r1.json())
    prob = completion_problem(first)
    if prob is not None:
        raise Fail(prob)
    r2 = t.post(f"/checkout-sessions/{cid}/complete", p, h)
    t.check(r2.status_code == 200 and r2.json() == r1.json(), "Idempotency complete mismatch")
    p3 = get_valid_payment_payload()
    p3["payment"]["instruments"][0]["credential"]["token"] = "different_token"
    t.assert_status(t.post(f"/checkout-sessions/{cid}/complete", p3, h), 409)


@test()
def idempotency__test_idempotency_cancel(t):
    cid = model(t.create_checkout_session())["id"]
    h = t.get_headers(idempotency_key=str(uuid.uuid4()))
    r1 = t.post(f"/checkout-sessions/{cid}/cancel", None, h)
    t.assert_status(r1, 200)
    r2 = t.post(f"/checkout-sessions/{cid}/cancel", None, h)
    t.check(r2.status_code == 200 and r2.json() == r1.json(), "Idempotency cancel mismatch")


# protocol_test.py
def _shopping_service(t):
    st, _, prof = t.B.handle("GET", "/.well-known/ucp", {})
    t.check(st == 200, "discovery")
    u = prof.get("ucp", prof)
    svcs = u.get("services", {}).get("dev.ucp.shopping")
    t.check(svcs, "Shopping service not found in discovery")
    entries = svcs if isinstance(svcs, list) else [svcs]
    return u, next((e for e in entries if e.get("transport") == "rest"), entries[0])


@test()
def protocol__test_shopping_service_advertisement(t):
    import re
    u, s = _shopping_service(t)
    dv = u.get("version")
    expected = dv.get("root", "") if isinstance(dv, dict) else str(dv)
    t.check(re.match(r"^\d{4}-\d{2}-\d{2}$", str(s.get("version"))), "date-based version")
    t.check(s.get("version") == expected, "service version")
    t.check(s.get("transport") == "rest" and s.get("endpoint") is not None, "rest endpoint")


@test()
def protocol__test_version_negotiation(t):
    future = unsupported_version_profile_url()
    if future is None:
        raise Skip("environment: profile served elsewhere")
    u, s = _shopping_service(t)
    t.check(s.get("transport") == "rest" and s.get("endpoint"), "rest endpoint")
    url = str(s["endpoint"]).rstrip("/") + "/checkout-sessions"
    body = t.create_checkout_payload()
    r = t.request("POST", url, body, t.get_headers())
    t.assert_status(r, [200, 201])
    a = r.json()
    t.check(isinstance(a, dict) and (a.get("ucp") or {}).get("status", "success") != "error", "error status")
    t.check((a.get("ucp") or {}).get("version") == t.ucp_version, "negotiated version not echoed")
    r = t.request("POST", url, body, t.get_headers(custom_profile_url=future))
    t.check(r.status_code in (422, 200), f"version_unsupported status {r.status_code}")
    d = r.json()
    t.check(isinstance(d, dict) and d.get("id") is None, "resourceless")
    if isinstance(d.get("messages"), list):
        errs = error_messages(d)
        t.check(errs, "errors")
        t._error_envelope(errs)
        t.check((d.get("ucp") or {}).get("status") == "error", "ucp.status error")
        t.check(any(m.get("code") == "version_unsupported" for m in errs), "code")
        return
    t.check(r.status_code == 422 and d.get("code") == "version_unsupported" and str(d.get("content", "")).strip(),
            f"422 version_unsupported: {r.text}")


# totals_test.py
def _created_totals(t):
    totals = t.create_checkout_session(select_fulfillment=True).get("totals")
    t.check(isinstance(totals, list) and totals, "totals[] list")
    return totals


@test()
def totals__test_single_subtotal_entry(t):
    t.check(len([x for x in _created_totals(t) if x.get("type") == "subtotal"]) == 1, "one subtotal")


@test()
def totals__test_single_total_entry(t):
    t.check(len([x for x in _created_totals(t) if x.get("type") == "total"]) == 1, "one total")


@test()
def totals__test_entries_have_type_and_amount(t):
    for e in _created_totals(t):
        t.check(isinstance(e.get("type"), str) and e["type"] and isinstance(e.get("amount"), int)
                and not isinstance(e["amount"], bool), f"entry {e}")


@test()
def totals__test_additive_entries_non_negative(t):
    add = [x for x in _created_totals(t) if x.get("type") in {"subtotal", "fulfillment", "tax", "fee"}]
    t.check(add, "at least one additive entry")
    for e in add:
        t.check(e["amount"] >= 0, f"negative {e}")


@test((CO, "dev.ucp.shopping.discount"))
def totals__test_discount_entry_is_negative(t):
    raise Fail("not reached unless discount is advertised")


# ---------------------------------------------------------------- runner
def run(mutant=None):
    results = {}
    for name, caps, fn in TESTS:
        B = make_business()
        if mutant:
            import mutants
            mutants.apply(B, mutant)
        t = T(B)
        try:
            for c in caps:
                t.requires_capability(c)
            fn(t)
            results[name] = {"outcome": "PASS"}
        except Skip as e:
            results[name] = {"outcome": "SKIP", "why": str(e)[:300]}
        except AssertionError as e:
            results[name] = {"outcome": "FAIL", "why": str(e)[:400]}
        except Exception as e:  # an error inside a test is a failure, as under absltest
            tb = traceback.extract_tb(e.__traceback__)[-1]
            results[name] = {"outcome": "FAIL", "why": f"{type(e).__name__}: {e!s}"[:300] + f" ({tb.name})"}
    return results


if __name__ == "__main__":
    res = run(opts.get("--mutant"))
    counts = {k: sum(1 for r in res.values() if r["outcome"] == k) for k in ("PASS", "FAIL", "SKIP")}
    json.dump({"agent_profile_url": AGENT_URL, "gate_fulfillment_variant": GATE, "pr212_variant": PR212, "mutant": opts.get("--mutant"), "counts": counts, "tests": res},
              open(out_path, "w"), indent=1, sort_keys=True)
    print(len(res), counts)

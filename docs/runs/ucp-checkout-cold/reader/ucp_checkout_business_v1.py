"""A UCP Business for the Checkout capability (REST binding), written from the specification text alone.

Sources (ucp 85acc4d13a26a8edc97178cf6e1cf04eddfcddc2, see ../PINS.txt):
  docs/specification/shopping/checkout/index.md (Overview to Operations, Entities as needed),
  shopping/checkout/rest.md (Operations, Examples, Status Codes, Error Responses),
  shopping/cart/index.md (Cart-to-Checkout Conversion),
  overview/index.md (Error Handling, Response Discrimination, Error Codes, Response Capability Selection,
  Actions paragraph on idempotency), signatures.md (Replay Protection),
  and the JSON schemas shopping/checkout.json, buyer.json, order_confirmation.json, payment.json,
  payment_instrument.json, link.json, common/types/context.json, ucp.json.
No implementation and no conformance checkout test was read before this file was frozen.

The cart side, negotiation helpers, line pricing and the RFC 8941 parser come from the frozen cart reader
(ucp_cart_business_v1.py, unchanged; its hash is in ../FREEZE.txt). This file adds the Checkout capability.

Extensions (fulfillment, discount, AP2, buyer consent) and Actions are not modelled: this Business does not
advertise them, so they are never negotiated.

Reading choices where the text leaves a choice to the Business are marked CHOICE.
"""
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone

import ucp_cart_business_v1 as cartmod
from ucp_cart_business_v1 import CartBusiness, ProtocolError, Invalid, parse_sf_dictionary, identity, \
    DEFAULT_IDENTITY, _is_int

CHECKOUT_CAP = "dev.ucp.shopping.checkout"
CART_CAP = cartmod.CART_CAP
TERMINAL = ("completed", "canceled")
NONTERMINAL = ("incomplete", "requires_escalation", "ready_for_complete", "complete_in_progress")
JSON = {"Content-Type": "application/json"}


class CommerceBusiness(CartBusiness):
    """catalog as in CartBusiness, plus optional per-item "requires_buyer_review": True.

    recognized_claims: eligibility claims this Business accepts (others are ignored with a warning).
    verified_claims: accepted claims this Business has verified (out of band).
    payment_handlers: the Business's handler registry for checkout responses.
    async_complete: when True, Complete Checkout is accepted as complete_in_progress and the next Get completes it.
    """

    def __init__(self, catalog, fetch_profile, cart_enabled=True, recognized_claims=(), verified_claims=(),
                 payment_handlers=None, async_complete=False, **kw):
        super().__init__(catalog, fetch_profile, **kw)
        self.cart_enabled = cart_enabled
        self.recognized_claims = set(recognized_claims)
        self.verified_claims = set(verified_claims)
        self.payment_handlers = payment_handlers if payment_handlers is not None else {
            "com.example.pay": [{"id": "pay_1", "version": self.version,
                                 "available_instruments": [{"type": "card"}], "config": {}}]}
        self.async_complete = async_complete
        self.checkouts = {}
        self._co_seq = 0
        self._order_seq = 0

    # ---------------------------------------------------------- profile
    def business_profile(self):
        prof = super().business_profile()
        caps = prof["ucp"]["capabilities"]
        if not self.cart_enabled:
            caps.pop(CART_CAP, None)
        caps[CHECKOUT_CAP] = [{
            "version": self.version,
            "spec": f"https://ucp.dev/{self.version}/specification/shopping/checkout",
            "schema": f"https://ucp.dev/{self.version}/schemas/shopping/checkout.json",
        }]
        prof["ucp"]["payment_handlers"] = self.payment_handlers
        return prof

    # ---------------------------------------------------------- negotiation
    def negotiate_all(self, headers):
        """Discovery and version checks as in the cart reader; returns (version, intersection dict)."""
        raw = None
        for k, v in headers.items():
            if k.lower() == "ucp-agent":
                raw = v
        if raw is None:
            raise ProtocolError(400, "invalid_profile_url", "UCP-Agent header is missing", self.continue_url)
        try:
            d = parse_sf_dictionary(raw)
        except ValueError:
            raise ProtocolError(400, "invalid_profile_url", "UCP-Agent is not an RFC 8941 dictionary",
                                self.continue_url)
        url = d.get("profile")
        if not isinstance(url, str) or not re.match(r"^https://[^/\s?#]+", url):
            raise ProtocolError(400, "invalid_profile_url", "profile is not an https URL string", self.continue_url)
        try:
            ok, body = self.fetch_profile(url)
        except Exception:
            ok, body = False, None
        if not ok:
            raise ProtocolError(424, "profile_unreachable", "Unable to fetch agent profile", self.continue_url)
        try:
            prof = json.loads(body) if isinstance(body, (bytes, str)) else body
        except ValueError:
            raise ProtocolError(422, "profile_malformed", "Agent profile is not valid JSON", self.continue_url)
        if not isinstance(prof, dict) or not isinstance(prof.get("ucp"), dict):
            raise ProtocolError(422, "profile_malformed", "Agent profile has no ucp object", self.continue_url)
        pu = prof["ucp"]
        if not isinstance(pu.get("version"), str) or not isinstance(pu.get("services"), dict) \
                or not isinstance(pu.get("payment_handlers"), dict):
            raise ProtocolError(422, "profile_malformed", "Agent profile lacks version, services or payment_handlers",
                                self.continue_url)
        caps = pu.get("capabilities", {})
        if not isinstance(caps, dict):
            raise ProtocolError(422, "profile_malformed", "capabilities is not a registry", self.continue_url)
        pv = pu["version"]
        if pv != self.version and pv not in self.supported_versions:
            raise ProtocolError(422, "version_unsupported",
                                f"Protocol version {pv} is not supported. This business implements version "
                                f"{self.version}.", self.continue_url)
        mine = self.business_profile()["ucp"]["capabilities"]
        active = {}
        for name, entries in mine.items():
            theirs = caps.get(name)
            if not isinstance(theirs, list):
                continue
            tv = {e.get("version") for e in theirs if isinstance(e, dict)}
            shared = sorted(({e["version"] for e in entries} & tv) - {None})
            if shared and pv == self.version:
                active[name] = [{"version": shared[-1]}]
        return pv, active

    def negotiate(self, headers):
        # The cart operations keep the cart reader's contract (None when the cart is not in the intersection).
        pv, active = self.negotiate_all(headers)
        if CART_CAP not in active:
            return pv, None
        return pv, {CART_CAP: active[CART_CAP]}

    # ---------------------------------------------------------- helpers
    def _expires(self):
        t = datetime.strptime(self.now, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        return (t + timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")  # default TTL 6 hours from creation

    def _co_url(self, co_id):
        return f"{self.base_url}/checkout-sessions/{co_id}"

    def _lines_out(self, lines):
        out = []
        for li in lines:
            item = {"id": li["item_id"], "title": li["title"], "price": li["price"]}
            if li["quantity_unit"] is not None and identity(li["quantity_unit"]) != DEFAULT_IDENTITY:
                item["quantity_unit"] = dict(li["quantity_unit"])
            o = {"id": li["id"], "item": item, "quantity": li["quantity"], "totals": [dict(t) for t in li["totals"]]}
            if li.get("parent_id"):
                o["parent_id"] = li["parent_id"]
            out.append(o)
        return out

    # ---------------------------------------------------------- state
    def _state_messages(self, co):
        """Messages derived from the current checkout state (not from the last operation)."""
        msgs = []
        if not [li for li in co["line_items"] if not li.get("parent_id")]:
            # CHOICE: a checkout with no line items cannot be completed; it is incomplete with a recoverable error.
            msgs.append({"type": "error", "code": "missing", "severity": "recoverable", "path": "$.line_items",
                         "content": "At least one line item is required"})
        buyer = co.get("buyer") or {}
        if not isinstance(buyer.get("email"), str) or not buyer.get("email"):
            # CHOICE: this Business requires a buyer email before completion (the REST create example's message).
            msgs.append({"type": "error", "code": "missing", "severity": "recoverable", "path": "$.buyer.email",
                         "content": "Buyer email is required"})
        claims = ((co.get("context") or {}).get("eligibility")) or []
        for i, c in enumerate(claims):
            if c in self.recognized_claims:
                if c not in self.verified_claims:
                    msgs.append({"type": "info", "code": "eligibility_accepted",
                                 "path": f"$.context.eligibility[{i}]",
                                 "content": f"Claim {c} accepted; it must be verified before completion."})
            else:
                # Unrecognized claims MUST NOT block; the Business SHOULD warn.
                msgs.append({"type": "warning", "code": "eligibility_not_accepted",
                             "path": f"$.context.eligibility[{i}]",
                             "content": f"Claim {c} is not recognized."})
        for idx, li in enumerate(co["line_items"]):
            if not li.get("parent_id") and self.catalog.get(li["item_id"], {}).get("requires_buyer_review"):
                msgs.append({"type": "error", "code": "requires_review", "severity": "requires_buyer_review",
                             "path": f"$.line_items[{idx}]",
                             "content": f"Item {li['item_id']} requires buyer review before the order is placed."})
        return msgs

    def _unresolved_claims(self, co):
        claims = ((co.get("context") or {}).get("eligibility")) or []
        return [c for c in claims if c in self.recognized_claims and c not in self.verified_claims]

    def _recompute(self, co):
        """Sets co["status"] for a non-terminal, non-in-progress checkout from its messages."""
        if co["status"] in TERMINAL or co["status"] == "complete_in_progress":
            return
        msgs = co["op_messages"] + self._state_messages(co)
        errs = [m for m in msgs if m["type"] == "error"]
        if any(m["severity"] in ("recoverable", "unrecoverable") for m in errs) or self._unresolved_claims(co):
            # CHOICE: recoverable errors are resolved first, so they keep the checkout incomplete even when a
            # requires_* error is also present.
            co["status"] = "incomplete"
        elif any(m["severity"] in ("requires_buyer_input", "requires_buyer_review") for m in errs):
            co["status"] = "requires_escalation"
        else:
            co["status"] = "ready_for_complete"

    def render_checkout(self, co, version, active, extra_messages=None):
        sub = sum(li["amount"] for li in co["line_items"] if not li.get("parent_id"))
        ucp = {"version": version, "status": "success",
               "capabilities": {CHECKOUT_CAP: active[CHECKOUT_CAP]},  # Response Capability Selection
               "payment_handlers": self.payment_handlers}
        body = {"ucp": ucp, "id": co["id"], "status": co["status"], "currency": self.currency,
                "line_items": self._lines_out(co["line_items"]),
                # CHOICE: no tax and no fulfillment; total equals subtotal.
                "totals": [{"type": "subtotal", "amount": sub}, {"type": "total", "amount": sub}],
                "links": [{"type": "terms_of_service", "url": self.base_url + "/terms"}],
                "expires_at": co["expires_at"]}
        for k in ("buyer", "context", "payment"):
            if co.get(k) is not None:
                body[k] = co[k]
        if co["status"] not in TERMINAL:
            body["continue_url"] = self._co_url(co["id"])  # MUST for requires_escalation, SHOULD otherwise
        if co["status"] == "completed":
            body["order"] = dict(co["order"])
        msgs = []
        if co["status"] not in TERMINAL:
            msgs = list(co["op_messages"]) + self._state_messages(co)
        msgs += list(extra_messages or [])
        if msgs:
            body["messages"] = msgs
        return body

    def co_error(self, version, active, code, content, severity="unrecoverable"):
        return self.error_response(version, code, content, {CHECKOUT_CAP: active[CHECKOUT_CAP]}, severity)

    # ---------------------------------------------------------- line items (checkout stock rule)
    def _resolve_checkout_lines(self, req_lines, previous, op):
        """Cart resolution with one difference. CHOICE: when some but not all requested units are in stock,
        the quantity is adjusted to what is available with a quantity_adjusted warning (the REST example);
        with no stock at all the line is out_of_stock (recoverable) as in the cart reader."""
        adj = []
        patched = []
        for rl in req_lines:
            rl = dict(rl)
            p = self.catalog.get(rl["item"]["id"]) if rl.get("parent_id") is None else None
            if p is not None and p.get("available", True) and p.get("stock") is not None \
                    and 0 < p["stock"] < rl["quantity"]:
                asserted = rl["item"].get("quantity_unit")
                if asserted is None or identity(asserted) == identity(p.get("quantity_unit")):
                    adj.append((rl["item"]["id"], rl["quantity"], p["stock"]))
                    rl["quantity"] = p["stock"]
            patched.append(rl)
        lines, messages, requested = self._resolve_lines(patched, previous, op)
        for item_id, want, got in adj:
            for idx, li in enumerate(lines):
                if li["item_id"] == item_id and not li.get("parent_id") and li["quantity"] == got:
                    messages.append({"type": "warning", "code": "quantity_adjusted",
                                     "path": f"$.line_items[{idx}].quantity",
                                     "content": f"Quantity adjusted, requested {want} units but only {got} "
                                                f"available"})
                    break
        return lines, messages, requested

    # ---------------------------------------------------------- request validation
    def parse_checkout_body(self, body_bytes, op):
        try:
            obj = json.loads(body_bytes.decode("utf-8")) if body_bytes else None
        except (ValueError, UnicodeDecodeError):
            raise Invalid("body is not valid JSON")
        if obj is None and op == "cancel":
            return {}
        if not isinstance(obj, dict):
            raise Invalid("body is not a JSON object")
        if op == "create":
            if "line_items" not in obj and "cart_id" not in obj:
                # MUST reject a create request with neither line_items nor cart_id, without creating a checkout.
                raise Invalid("line_items or cart_id is required")
            if "cart_id" in obj and not isinstance(obj["cart_id"], str):
                raise Invalid("cart_id must be a string")
        if op in ("create", "update") and "line_items" in obj:
            self.parse_body(json.dumps({"line_items": obj["line_items"]}).encode(), "create")
        if op == "update" and not isinstance(obj.get("line_items"), list):
            raise Invalid("line_items is required on update")
        for k in ("buyer", "context", "signals", "attribution", "payment"):
            if k in obj and not isinstance(obj[k], dict):
                raise Invalid(f"{k} must be an object")
        if isinstance(obj.get("context"), dict) and "eligibility" in obj["context"]:
            el = obj["context"]["eligibility"]
            if not isinstance(el, list) or not all(isinstance(x, str) for x in el) or len(set(el)) != len(el):
                raise Invalid("context.eligibility must be an array of unique strings")
        if "payment" in obj:
            ins = obj["payment"].get("instruments", [])
            if not isinstance(ins, list):
                raise Invalid("payment.instruments must be an array")
            for i, x in enumerate(ins):
                if not isinstance(x, dict) or not all(isinstance(x.get(f), str) for f in ("id", "handler_id", "type")):
                    raise Invalid(f"payment.instruments[{i}] needs id, handler_id and type")
        if op == "complete" and not isinstance(obj.get("payment"), dict):
            raise Invalid("payment is required on complete")
        return obj

    # ---------------------------------------------------------- operations
    def co_create(self, req, version, active):
        cart_id = req.get("cart_id")
        source_cart = None
        if cart_id is not None:
            if CART_CAP not in active:
                # MUST reject; MUST NOT fall back to inline line_items.
                # CHOICE: rejected as an invalid request (400), like a request with no item source.
                raise ProtocolError(400, "invalid_request", "cart_id requires the negotiated Cart capability")
            source_cart = self.carts.get(cart_id)
            if source_cart is None:
                return 200, self.co_error(version, active, "not_found", "Cart not found or has expired")
            for co in self.checkouts.values():
                # Idempotent conversion. CHOICE: "incomplete" is read as any state before Complete is accepted.
                if co.get("cart_id") == cart_id and co["status"] in ("incomplete", "requires_escalation",
                                                                     "ready_for_complete"):
                    # CHOICE: an existing session is returned with 200, not 201.
                    return 200, self.render_checkout(co, version, active)
            req_lines = [{"id": li["id"], "item": {"id": li["item_id"], **(
                {"quantity_unit": li["quantity_unit"]} if li["quantity_unit"] is not None else {})},
                          "quantity": li["quantity"]} for li in source_cart["line_items"] if not li.get("parent_id")]
            buyer, context = source_cart.get("buyer"), source_cart.get("context")  # cart wins over the payload
        else:
            req_lines = req["line_items"]
            buyer, context = req.get("buyer"), req.get("context")
        lines, messages, requested = self._resolve_checkout_lines(req_lines, [], "create")
        if requested > 0 and not lines:
            code = "out_of_stock" if any(m["code"] == "out_of_stock" for m in messages) else messages[0]["code"]
            return 200, self.co_error(version, active, code, "None of the requested items are available for purchase")
        self._co_seq += 1
        co = {"id": f"chk_{self._co_seq}", "status": "incomplete", "line_items": lines, "buyer": buyer,
              "context": context, "payment": req.get("payment"), "op_messages": messages,
              "expires_at": self._expires(), "cart_id": cart_id, "order": None}
        self._recompute(co)
        self.checkouts[co["id"]] = co
        return 201, self.render_checkout(co, version, active)

    def _not_allowed(self, co, version, active, what):
        # CHOICE: an operation the current status does not permit returns the current checkout, unchanged,
        # with an error message (the cancel rule's "error indicating the operation is not allowed").
        return 200, self.render_checkout(co, version, active, [{
            "type": "error", "code": "invalid_status", "severity": "unrecoverable",
            "content": f"Cannot {what} a checkout in status {co['status']}"}])

    def co_get(self, co_id, version, active):
        co = self.checkouts.get(co_id)
        if co is None:
            return 200, self.co_error(version, active, "not_found", "Checkout not found or has expired")
        if co["status"] == "complete_in_progress":
            self._place_order(co)  # CHOICE: asynchronous processing finishes by the next Get
        return 200, self.render_checkout(co, version, active)

    def co_update(self, co_id, req, version, active):
        co = self.checkouts.get(co_id)
        if co is None:
            return 200, self.co_error(version, active, "not_found", "Checkout not found or has expired")
        if co["status"] in TERMINAL:
            return self._not_allowed(co, version, active, "update")  # completed is immutable
        if co["status"] == "complete_in_progress":
            # MUST leave the Checkout unchanged and return it with a recoverable error Message.
            return 200, self.render_checkout(co, version, active, [{
                "type": "error", "code": "invalid_status", "severity": "recoverable",
                "content": "Checkout completion is in progress; it cannot be updated"}])
        lines, messages, _ = self._resolve_checkout_lines(req["line_items"], co["line_items"], "update")
        # Full replacement: fields omitted from the request are cleared.
        co["line_items"] = lines
        co["buyer"] = req.get("buyer")
        co["context"] = req.get("context")
        co["payment"] = req.get("payment")
        co["op_messages"] = messages
        co["status"] = "incomplete"
        self._recompute(co)
        if co.get("cart_id") in self.carts:
            # SHOULD reflect checkout modifications back to the linked cart.
            self.carts[co["cart_id"]]["line_items"] = [dict(li) for li in lines]
        return 200, self.render_checkout(co, version, active)

    def _place_order(self, co):
        self._order_seq += 1
        co["order"] = {"id": f"order_{self._order_seq}",
                       "permalink_url": f"{self.base_url}/orders/order_{self._order_seq}"}
        co["status"] = "completed"
        co["op_messages"] = []

    def co_complete(self, co_id, req, version, active):
        co = self.checkouts.get(co_id)
        if co is None:
            return 200, self.co_error(version, active, "not_found", "Checkout not found or has expired")
        if co["status"] in TERMINAL or co["status"] == "complete_in_progress":
            return self._not_allowed(co, version, active, "complete")
        self._recompute(co)
        if co["status"] != "ready_for_complete":
            # Not ready: the current checkout with its messages (incomplete or requires_escalation).
            if self._unresolved_claims(co):
                idx = [i for i, c in enumerate(co["context"]["eligibility"]) if c in self._unresolved_claims(co)]
                return 200, self.render_checkout(co, version, active, [{
                    "type": "error", "code": "eligibility_invalid", "severity": "recoverable",
                    "path": f"$.context.eligibility[{i}]",
                    "content": "Eligibility claim could not be verified"} for i in idx])
            return 200, self.render_checkout(co, version, active)
        # Complete is a command: only payment (and signals) are read; purchase terms are not changed.
        ins = req["payment"].get("instruments", [])
        chosen = [x for x in ins if x.get("selected")] or ins[:1]
        handler_ids = {h.get("id") for hs in self.payment_handlers.values() for h in hs}
        if not chosen or chosen[0]["handler_id"] not in handler_ids:
            # CHOICE: an unusable instrument is payment_failed (recoverable); the checkout goes back to incomplete.
            co["status"] = "incomplete"
            return 200, self.render_checkout(co, version, active, [{
                "type": "error", "code": "payment_failed", "severity": "recoverable", "path": "$.payment",
                "content": "No selected instrument from a supported payment handler"}])
        co["payment"] = req["payment"]
        if self.async_complete:
            co["status"] = "complete_in_progress"
            co["op_messages"] = []
        else:
            self._place_order(co)
        return 200, self.render_checkout(co, version, active)

    def co_cancel(self, co_id, version, active):
        co = self.checkouts.get(co_id)
        if co is None:
            return 200, self.co_error(version, active, "not_found", "Checkout not found or has expired")
        if co["status"] in TERMINAL:
            return self._not_allowed(co, version, active, "cancel")
        co["status"] = "canceled"
        co["op_messages"] = []
        return 200, self.render_checkout(co, version, active)

    # ---------------------------------------------------------- dispatch
    def _handle(self, method, path, headers, body_bytes):
        p = path.split("?", 1)[0]
        m_one = re.fullmatch(r"/checkout-sessions/([^/]+)", p)
        m_act = re.fullmatch(r"/checkout-sessions/([^/]+)/(complete|cancel)", p)
        if method == "POST" and p == "/checkout-sessions":
            op, co_id = "create", None
        elif method == "GET" and m_one:
            op, co_id = "get", m_one.group(1)
        elif method == "PUT" and m_one:
            op, co_id = "update", m_one.group(1)
        elif method == "POST" and m_act:
            op, co_id = m_act.group(2), m_act.group(1)
        else:
            return super()._handle(method, path, headers, body_bytes)  # profile and cart routes

        version, active = self.negotiate_all(headers)

        idem_key, slot = None, None
        if op != "get":
            for k, v in headers.items():
                if k.lower() == "idempotency-key":
                    idem_key = v
            if idem_key is not None:
                digest = hashlib.sha256(body_bytes).hexdigest()
                slot = ("checkout:" + op, co_id, idem_key)  # CHOICE: per operation type and target, as for carts
                hit = self.idem.get(slot)
                if hit is not None:
                    if hit[0] != digest:
                        raise ProtocolError(409, "idempotency_conflict",
                                            "Idempotency-Key reused with a different payload")
                    return hit[1]

        if CHECKOUT_CAP not in active:
            result = 200, JSON, self.error_response(
                version, "capabilities_incompatible", "No compatible capabilities in the intersection", {})
        elif op == "get":
            result = (*self.co_get(co_id, version, active),)
            result = result[0], JSON, result[1]
        else:
            try:
                req = self.parse_checkout_body(body_bytes, op)
            except Invalid as e:
                raise ProtocolError(400, "invalid_request", str(e))
            if op == "create":
                status, body = self.co_create(req, version, active)
            elif op == "update":
                status, body = self.co_update(co_id, req, version, active)
            elif op == "complete":
                status, body = self.co_complete(co_id, req, version, active)
            else:
                status, body = self.co_cancel(co_id, version, active)
            result = status, JSON, body
        if slot is not None:
            self.idem[slot] = (hashlib.sha256(body_bytes).hexdigest(), result)
        return result

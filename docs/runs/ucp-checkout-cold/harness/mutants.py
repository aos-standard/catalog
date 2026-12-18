"""One-rule mutants of the frozen checkout reader. Each breaks exactly one rule the reader follows.
apply(B, name) patches the CommerceBusiness instance B. LIVENESS in liveness.py shows each one changes behaviour."""
import copy

import ucp_checkout_business_v1 as U

RULES = {
    "neither_source_accepted": "create with neither line_items nor cart_id MUST be rejected (checkout Create)",
    "cart_id_falls_back_inline": "cart_id without Cart negotiated MUST be rejected, MUST NOT fall back to line_items",
    "conversion_not_idempotent": "an existing incomplete checkout for cart_id MUST be returned (cart Conversion)",
    "cart_not_authoritative": "cart contents MUST be used over overlapping payload fields (cart Conversion)",
    "escalation_no_continue_url": "continue_url MUST be provided on requires_escalation",
    "escalation_no_buyer_message": "requires_escalation MUST carry a requires_buyer_* message",
    "continue_url_http": "continue_url MUST be an absolute HTTPS URL",
    "completed_without_order": "a synchronously completed checkout carries order (Complete Checkout)",
    "in_progress_with_order": "complete_in_progress MUST NOT contain order",
    "update_in_progress_applies": "Update during complete_in_progress MUST leave the Checkout unchanged",
    "completed_mutable": "a completed checkout is immutable (Business guidelines)",
    "cancel_completed_allowed": "cancel of a completed checkout SHOULD fail as not allowed",
    "complete_canceled_places_order": "Complete places the order from ready_for_complete only",
    "update_canceled_applies": "a canceled session is invalid; updates are refused (reader's reading)",
    "second_complete_new_order": "a completed checkout is immutable; a second Complete places no new order",
    "unrecognized_claim_blocks": "unrecognized eligibility claims MUST NOT block the checkout",
    "unverified_claim_completes": "MUST NOT complete with unresolved eligibility claims",
    "two_total_entries": "totals MUST contain exactly one total entry",
    "two_subtotal_entries": "totals MUST contain exactly one subtotal entry",
    "total_not_sum": "total equals the sum of the other entries (Totals Verification)",
    "line_total_ignores_quantity": "line total MUST be price x quantity",
    "negative_fee": "additive entries (subtotal, fulfillment, tax, fee) MUST be non-negative",
    "adopts_caller_continue_url": "continue_url is response-only (ucp_request: omit)",
    "adopts_caller_order": "order is response-only (ucp_request: omit)",
    "idempotency_reexecutes": "duplicate Idempotency-Key with matching payload returns the cached response",
    "idempotency_no_conflict": "duplicate Idempotency-Key with a different payload MUST get 409",
    "cancel_does_not_cancel": "non-terminal checkouts SHOULD be cancelable",
    "caps_include_cart": "a Checkout response's ucp.capabilities MUST NOT include cart (Response Capability Selection)",
    "version_not_echoed": "the negotiated version is included in every response",
    "version_unsupported_accepted": "an unsupported platform version MUST get version_unsupported",
    "update_drops_buyer": "Update is a full replacement: the buyer sent is the buyer stored",
    "update_ignores_quantity": "Update replaces line_items: the quantity sent is the quantity stored",
    "all_unavailable_returns_resource": "when no checkout can be created, the response carries no resource",
}


def _post_render(B, f):
    orig = B.render_checkout

    def render(co, version, active, extra_messages=None):
        return f(co, orig(co, version, active, extra_messages))
    B.render_checkout = render


def apply(B, name):
    if name not in RULES:
        raise SystemExit(f"unknown mutant {name}")
    if name == "neither_source_accepted":
        orig = B.parse_checkout_body

        def p(body, op):
            if op == "create":
                import json
                obj = json.loads(body.decode() or "{}")
                if isinstance(obj, dict) and "line_items" not in obj and "cart_id" not in obj:
                    obj["line_items"] = []
                    body = json.dumps(obj).encode()
            return orig(body, op)
        B.parse_checkout_body = p
    elif name == "cart_id_falls_back_inline":
        orig = B.co_create

        def c(req, version, active):
            if req.get("cart_id") is not None and U.CART_CAP not in active:
                req = dict(req)
                req.pop("cart_id")
                req.setdefault("line_items", [])
            return orig(req, version, active)
        B.co_create = c
    elif name == "conversion_not_idempotent":
        orig = B.co_create

        def c(req, version, active):
            if req.get("cart_id") is not None:
                saved = {k: v.get("cart_id") for k, v in B.checkouts.items()}
                for v in B.checkouts.values():
                    if v.get("cart_id") == req["cart_id"]:
                        v["cart_id"] = None
                try:
                    return orig(req, version, active)
                finally:
                    for k, cid in saved.items():
                        if k in B.checkouts:
                            B.checkouts[k]["cart_id"] = cid
            return orig(req, version, active)
        B.co_create = c
    elif name == "cart_not_authoritative":
        orig = B.co_create

        def c(req, version, active):
            if req.get("cart_id") is not None and req.get("line_items") and U.CART_CAP in active \
                    and req["cart_id"] in B.carts:
                cart = B.carts[req["cart_id"]]
                saved = cart["line_items"]
                cart["line_items"] = B._resolve_lines(req["line_items"], [], "create")[0]
                try:
                    return orig(req, version, active)
                finally:
                    cart["line_items"] = saved
            return orig(req, version, active)
        B.co_create = c
    elif name == "escalation_no_continue_url":
        def f(co, body):
            if body.get("status") == "requires_escalation":
                body.pop("continue_url", None)
            return body
        _post_render(B, f)
    elif name == "escalation_no_buyer_message":
        def f(co, body):
            if body.get("status") == "requires_escalation":
                body["messages"] = [m for m in body.get("messages", [])
                                    if m.get("severity") not in ("requires_buyer_input", "requires_buyer_review")]
                if not body["messages"]:
                    body.pop("messages")
            return body
        _post_render(B, f)
    elif name == "continue_url_http":
        def f(co, body):
            if "continue_url" in body:
                body["continue_url"] = body["continue_url"].replace("https://", "http://", 1)
            return body
        _post_render(B, f)
    elif name == "completed_without_order":
        def f(co, body):
            if body.get("status") == "completed":
                body.pop("order", None)
            return body
        _post_render(B, f)
    elif name == "in_progress_with_order":
        def f(co, body):
            if body.get("status") == "complete_in_progress":
                body["order"] = {"id": "order_pending", "permalink_url": B.base_url + "/orders/order_pending"}
            return body
        _post_render(B, f)
    elif name in ("update_in_progress_applies", "completed_mutable", "update_canceled_applies"):
        target = {"update_in_progress_applies": "complete_in_progress", "completed_mutable": "completed",
                  "update_canceled_applies": "canceled"}[name]
        orig = B.co_update

        def u(co_id, req, version, active):
            co = B.checkouts.get(co_id)
            if co is not None and co["status"] == target:
                lines, msgs, _ = B._resolve_checkout_lines(req["line_items"], co["line_items"], "update")
                co["line_items"], co["buyer"], co["context"] = lines, req.get("buyer"), req.get("context")
                return 200, B.render_checkout(co, version, active)
            return orig(co_id, req, version, active)
        B.co_update = u
    elif name == "cancel_completed_allowed":
        orig = B.co_cancel

        def c(co_id, version, active):
            co = B.checkouts.get(co_id)
            if co is not None and co["status"] == "completed":
                co["status"] = "canceled"
                return 200, B.render_checkout(co, version, active)
            return orig(co_id, version, active)
        B.co_cancel = c
    elif name in ("complete_canceled_places_order", "second_complete_new_order"):
        target = "canceled" if name == "complete_canceled_places_order" else "completed"
        orig = B.co_complete

        def c(co_id, req, version, active):
            co = B.checkouts.get(co_id)
            if co is not None and co["status"] == target:
                co["payment"] = req["payment"]
                B._place_order(co)
                return 200, B.render_checkout(co, version, active)
            return orig(co_id, req, version, active)
        B.co_complete = c
    elif name == "unrecognized_claim_blocks":
        orig = B._state_messages

        def s(co):
            msgs = orig(co)
            for m in msgs:
                if m.get("code") == "eligibility_not_accepted":
                    m.update({"type": "error", "severity": "recoverable"})
            return msgs
        B._state_messages = s
    elif name == "unverified_claim_completes":
        B._unresolved_claims = lambda co: []
    elif name == "two_total_entries":
        def f(co, body):
            t = next(x for x in body["totals"] if x["type"] == "total")
            body["totals"].append(dict(t))
            return body
        _post_render(B, f)
    elif name == "two_subtotal_entries":
        def f(co, body):
            body["totals"].insert(1, {"type": "subtotal", "amount": 0})
            return body
        _post_render(B, f)
    elif name == "total_not_sum":
        def f(co, body):
            for x in body["totals"]:
                if x["type"] == "total":
                    x["amount"] += 1
            return body
        _post_render(B, f)
    elif name == "line_total_ignores_quantity":
        def f(co, body):
            for li in body["line_items"]:
                for x in li["totals"]:
                    x["amount"] = li["item"]["price"]
            return body
        _post_render(B, f)
    elif name == "negative_fee":
        def f(co, body):
            tot = next(x for x in body["totals"] if x["type"] == "total")
            body["totals"].insert(-1, {"type": "fee", "amount": -100})
            tot["amount"] -= 100
            return body
        _post_render(B, f)
    elif name in ("adopts_caller_continue_url", "adopts_caller_order"):
        key = "continue_url" if name == "adopts_caller_continue_url" else "order"
        orig_create = B.co_create

        def c(req, version, active):
            st, body = orig_create(req, version, active)
            if key in req and isinstance(body, dict) and body.get("id") in B.checkouts:
                B.checkouts[body["id"]]["caller_" + key] = copy.deepcopy(req[key])
                body[key] = copy.deepcopy(req[key])
            return st, body

        def f(co, body):
            if "caller_" + key in co:
                body[key] = copy.deepcopy(co["caller_" + key])
            return body
        B.co_create = c
        _post_render(B, f)
    elif name in ("idempotency_reexecutes", "idempotency_no_conflict"):
        orig = B._handle

        def h(method, path, headers, body_bytes):
            if path.startswith("/checkout-sessions") and method != "GET":
                key = next((v for k, v in headers.items() if k.lower() == "idempotency-key"), None)
                if key is not None:
                    import hashlib
                    for slot in [s for s in B.idem if s[2] == key and s[0].startswith("checkout:")]:
                        same = B.idem[slot][0] == hashlib.sha256(body_bytes).hexdigest()
                        if (name == "idempotency_reexecutes" and same) or \
                                (name == "idempotency_no_conflict" and not same):
                            del B.idem[slot]
            return orig(method, path, headers, body_bytes)
        B._handle = h
    elif name == "cancel_does_not_cancel":
        orig = B.co_cancel

        def c(co_id, version, active):
            co = B.checkouts.get(co_id)
            if co is not None and co["status"] not in U.TERMINAL:
                return 200, B.render_checkout(co, version, active)
            return orig(co_id, version, active)
        B.co_cancel = c
    elif name == "caps_include_cart":
        def f(co, body):
            body["ucp"]["capabilities"][U.CART_CAP] = [{"version": B.version}]
            return body
        _post_render(B, f)
    elif name == "version_not_echoed":
        def f(co, body):
            body["ucp"]["version"] = "2026-01-23"
            return body
        _post_render(B, f)
    elif name == "version_unsupported_accepted":
        B.supported_versions = type("Any", (dict,), {"__contains__": lambda self, k: True})()
    elif name == "update_drops_buyer":
        orig = B.co_update

        def u(co_id, req, version, active):
            req = dict(req)
            req.pop("buyer", None)
            return orig(co_id, req, version, active)
        B.co_update = u
    elif name == "update_ignores_quantity":
        orig = B.co_update

        def u(co_id, req, version, active):
            co = B.checkouts.get(co_id)
            if co is not None:
                prev = {li["id"]: li["quantity"] for li in co["line_items"]}
                req = dict(req)
                req["line_items"] = [dict(li, quantity=prev.get(li.get("id"), li["quantity"]))
                                     for li in req["line_items"]]
            return orig(co_id, req, version, active)
        B.co_update = u
    elif name == "all_unavailable_returns_resource":
        orig = B.co_create

        def c(req, version, active):
            st, body = orig(req, version, active)
            if isinstance(body, dict) and (body.get("ucp") or {}).get("status") == "error" \
                    and body["messages"][0]["code"] in ("out_of_stock", "item_unavailable"):
                B._co_seq += 1
                co = {"id": f"chk_{B._co_seq}", "status": "incomplete", "line_items": [], "buyer": req.get("buyer"),
                      "context": req.get("context"), "payment": None, "op_messages": body["messages"],
                      "expires_at": B._expires(), "cart_id": None, "order": None}
                B.checkouts[co["id"]] = co
                return 201, B.render_checkout(co, version, active)
            return st, body
        B.co_create = c

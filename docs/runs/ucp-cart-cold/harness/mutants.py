"""One-rule mutants of the frozen reader. Each removes or changes one rule; the reader file itself is not edited.

make(name, U, catalog, fetch_profile, version) returns a CartBusiness subclass instance with that one change.
"""
import json
import re


def _sub(U, **overrides):
    return type("Mutant", (U.CartBusiness,), overrides)


def m_no_version_check(U):
    def negotiate(self, headers):
        v, active = U.CartBusiness.negotiate(self, headers)
        return v, active
    orig = U.CartBusiness.negotiate

    def negotiate2(self, headers):
        saved = self.supported_versions
        try:
            return orig(self, headers)
        except U.ProtocolError as e:
            if e.code == "version_unsupported":
                return self.version, {U.CART_CAP: [{"version": self.version}]}
            raise
        finally:
            self.supported_versions = saved
    return _sub(U, negotiate=negotiate2)


def m_no_intersection(U):
    orig = U.CartBusiness.negotiate

    def negotiate(self, headers):
        v, _ = orig(self, headers)
        return v, {U.CART_CAP: [{"version": self.version}]}
    return _sub(U, negotiate=negotiate)


def m_cancel_keeps_cart(U):
    def op_cancel(self, cart_id, version, active):
        cart = self.carts.get(cart_id)
        if cart is None:
            return 200, self.error_response(version, "not_found", "Cart not found or has expired", active)
        return 200, self.render(cart, version, active)
    return _sub(U, op_cancel=op_cancel)


def m_cancel_returns_after_clear(U):
    def op_cancel(self, cart_id, version, active):
        cart = self.carts.pop(cart_id, None)
        if cart is None:
            return 200, self.error_response(version, "not_found", "Cart not found or has expired", active)
        cart = dict(cart, line_items=[])
        return 200, self.render(cart, version, active)
    return _sub(U, op_cancel=op_cancel)


def m_buyer_not_kept(U):
    orig = U.CartBusiness.op_create

    def op_create(self, req, version, active):
        req = dict(req)
        req.pop("buyer", None)
        return orig(self, req, version, active)
    return _sub(U, op_create=op_create)


def m_not_found_html(U):
    orig = U.CartBusiness._handle

    def _handle(self, method, path, headers, body_bytes):
        st, h, b = orig(self, method, path, headers, body_bytes)
        if isinstance(b, dict) and b.get("ucp", {}).get("status") == "error" and \
                any(m.get("code") == "not_found" for m in b.get("messages", [])):
            return 404, {"Content-Type": "text/html"}, None
        return st, h, b
    return _sub(U, _handle=_handle)


def m_not_found_as_empty_cart(U):
    def op_get(self, cart_id, version, active):
        cart = self.carts.get(cart_id) or {"id": cart_id, "line_items": []}
        return 200, self.render(cart, version, active)
    return _sub(U, op_get=op_get)


def m_round_floor(U):
    from decimal import Decimal, ROUND_FLOOR

    def _price_line(self, item_id, quantity, qu, line_id):
        out = U.CartBusiness._price_line(self, item_id, quantity, qu, line_id)
        p = self.catalog[item_id]
        scale = U.identity(qu)[1]
        amt = int((Decimal(p["price"]) * quantity / (Decimal(10) ** scale)).quantize(Decimal(1), rounding=ROUND_FLOOR))
        out[0]["amount"] = amt
        out[0]["totals"] = [{"type": "subtotal", "amount": amt}, {"type": "total", "amount": amt}]
        return out
    return _sub(U, _price_line=_price_line)


def m_line_total_ignores_quantity(U):
    def _price_line(self, item_id, quantity, qu, line_id):
        out = U.CartBusiness._price_line(self, item_id, quantity, qu, line_id)
        amt = self.catalog[item_id]["price"]
        out[0]["amount"] = amt
        out[0]["totals"] = [{"type": "subtotal", "amount": amt}, {"type": "total", "amount": amt}]
        return out
    return _sub(U, _price_line=_price_line)


def m_no_total_entry(U):
    orig = U.CartBusiness.render

    def render(self, cart, version, active, messages=None):
        b = orig(self, cart, version, active, messages)
        b["totals"] = [t for t in b["totals"] if t["type"] != "total"]
        return b
    return _sub(U, render=render)


def m_total_not_sum(U):
    orig = U.CartBusiness.render

    def render(self, cart, version, active, messages=None):
        b = orig(self, cart, version, active, messages)
        for t in b["totals"]:
            if t["type"] == "total":
                t["amount"] += 1
        return b
    return _sub(U, render=render)


def m_ignore_quantity_unit_assertion(U):
    orig = U.CartBusiness._resolve_lines

    def _resolve_lines(self, req_lines, previous, op):
        rl = [dict(l, item={k: v for k, v in l["item"].items() if k != "quantity_unit"}) for l in req_lines]
        return orig(self, rl, previous, op)
    return _sub(U, _resolve_lines=_resolve_lines)


def m_no_stock_check(U):
    def make_cat(cat):
        return {k: dict(v, stock=None) for k, v in cat.items()}
    return ("catalog", make_cat)


def m_unknown_item_accepted(U):
    orig = U.CartBusiness._resolve_lines

    def _resolve_lines(self, req_lines, previous, op):
        for l in req_lines:
            iid = l["item"]["id"]
            if iid not in self.catalog:
                self.catalog[iid] = {"title": iid, "price": 0}
        return orig(self, req_lines, previous, op)
    return _sub(U, _resolve_lines=_resolve_lines)


def m_update_new_line_ids(U):
    orig = U.CartBusiness._resolve_lines

    def _resolve_lines(self, req_lines, previous, op):
        return orig(self, req_lines, [], "create")
    return _sub(U, _resolve_lines=_resolve_lines)


def m_update_appends(U):
    orig = U.CartBusiness.op_update

    def op_update(self, cart_id, req, version, active):
        cart = self.carts.get(cart_id)
        old = list(cart["line_items"]) if cart else []
        st, b = orig(self, cart_id, req, version, active)
        if cart is not None:
            cart["line_items"] = old + cart["line_items"]
            b = self.render(cart, version, active)
        return st, b
    return _sub(U, op_update=op_update)


def m_parent_lines_not_ignored(U):
    orig = U.CartBusiness._resolve_lines

    def _resolve_lines(self, req_lines, previous, op):
        rl = [{k: v for k, v in l.items() if k != "parent_id"} for l in req_lines]
        return orig(self, rl, previous, op)
    return _sub(U, _resolve_lines=_resolve_lines)


def m_idem_no_conflict(U):
    orig = U.CartBusiness._handle

    def _handle(self, method, path, headers, body_bytes):
        h = {k: v for k, v in headers.items() if k.lower() != "idempotency-key"}
        return orig(self, method, path, h, body_bytes)
    return _sub(U, _handle=_handle)


def m_caps_include_checkout(U):
    orig = U.CartBusiness.render

    def render(self, cart, version, active, messages=None):
        b = orig(self, cart, version, active, messages)
        b["ucp"]["capabilities"] = dict(b["ucp"]["capabilities"],
                                        **{"dev.ucp.shopping.checkout": [{"version": version}]})
        return b
    return _sub(U, render=render)


def m_no_ucp_version(U):
    orig = U.CartBusiness.render

    def render(self, cart, version, active, messages=None):
        b = orig(self, cart, version, active, messages)
        b["ucp"].pop("version", None)
        return b
    return _sub(U, render=render)


def m_error_with_resource(U):
    orig = U.CartBusiness.error_response

    def error_response(self, version, code, content, capabilities=None, severity="unrecoverable"):
        b = orig(self, version, code, content, capabilities, severity)
        b["id"] = "cart_ghost"
        b["line_items"] = []
        return b
    return _sub(U, error_response=error_response)


def m_no_schema_validation(U):
    orig = U.CartBusiness.parse_body

    def parse_body(self, body_bytes, op):
        try:
            return orig(self, body_bytes, op)
        except U.Invalid:
            obj = json.loads(body_bytes or b"{}")
            obj.setdefault("line_items", [])
            return obj
    return _sub(U, parse_body=parse_body)


def m_wrong_currency(U):
    orig = U.CartBusiness.render

    def render(self, cart, version, active, messages=None):
        b = orig(self, cart, version, active, messages)
        b["currency"] = "EUR"
        return b
    return _sub(U, render=render)


def m_cancel_totals_recomputed_zero(U):
    def op_cancel(self, cart_id, version, active):
        cart = self.carts.pop(cart_id, None)
        if cart is None:
            return 200, self.error_response(version, "not_found", "Cart not found or has expired", active)
        b = self.render(cart, version, active)
        for t in b["totals"]:
            t["amount"] = 0
        return 200, b
    return _sub(U, op_cancel=op_cancel)


def m_status_error_on_success(U):
    orig = U.CartBusiness.render

    def render(self, cart, version, active, messages=None):
        b = orig(self, cart, version, active, messages)
        b["ucp"]["status"] = "error"
        return b
    return _sub(U, render=render)


def m_no_continue_url(U):
    orig = U.CartBusiness.render

    def render(self, cart, version, active, messages=None):
        b = orig(self, cart, version, active, messages)
        b.pop("continue_url", None)
        return b
    return _sub(U, render=render)


def m_drop_context(U):
    orig = U.CartBusiness.render

    def render(self, cart, version, active, messages=None):
        b = orig(self, cart, version, active, messages)
        b.pop("context", None)
        return b
    return _sub(U, render=render)


MUTANTS = {n[2:]: f for n, f in sorted(globals().items()) if n.startswith("m_") and callable(f)}


def make(name, U, catalog, fetch_profile, version):
    r = MUTANTS[name](U)
    if isinstance(r, tuple) and r[0] == "catalog":
        return U.CartBusiness(r[1](catalog), fetch_profile, version=version)
    return r(catalog, fetch_profile, version=version)

"""A UCP Business for the Cart capability (REST binding), written from the specification text alone.

Sources (ucp 85acc4d13a26a8edc97178cf6e1cf04eddfcddc2, see ../PINS.txt):
  docs/specification/shopping/cart/index.md, shopping/cart/rest.md,
  shopping/checkout/index.md (Quantity and sale basis, Error Handling, Nested Line Items, Totals),
  overview/index.md (ucp namespace, Platform Advertisement, Negotiation, Version Selection, Quantities and units),
  signatures.md (Replay Protection), the rendered header requirements in main.py,
  and the JSON schemas under source/schemas (cart, line_item, item, quantity_unit, unit, totals).
No implementation and no conformance test was read before this file was frozen.

The Business is an in-process object: `handle(method, path, headers, body_bytes)` returns
(status, response_headers, body_obj_or_None). Network access is injected as `fetch_profile(url)`.

Reading choices where the text leaves a choice to the Business are marked CHOICE.
"""
import hashlib
import json
import re
from decimal import Decimal, ROUND_HALF_UP

MAX_INT = 9007199254740991
CART_CAP = "dev.ucp.shopping.cart"
DEFAULT_IDENTITY = ("C62", 0)


class ProtocolError(Exception):
    """A transport-level error: HTTP status plus an optional JSON body {code, content, continue_url}."""

    def __init__(self, status, code=None, content=None, continue_url=None):
        super().__init__(code or str(status))
        self.status, self.code, self.content, self.continue_url = status, code, content, continue_url


class Invalid(Exception):
    """Schema-invalid request payload (rejected like any other invalid payload)."""


# ---------------------------------------------------------------- RFC 8941 (UCP-Agent)
_KEY = re.compile(r"[a-z*][a-z0-9_\-.*]*")


def parse_sf_dictionary(value):
    """Minimal RFC 8941 Dictionary parser: members key=sf-string|token|integer|boolean, with parameters skipped.
    Returns dict key -> bare item. Raises ValueError on syntax errors."""
    if not isinstance(value, str):
        raise ValueError("not a string")
    s, i, out = value, 0, {}
    n = len(s)

    def skip_ows(j):
        while j < n and s[j] in " \t":
            j += 1
        return j

    def parse_string(j):
        assert s[j] == '"'
        j += 1
        buf = []
        while j < n:
            c = s[j]
            if c == "\\":
                if j + 1 >= n or s[j + 1] not in '"\\':
                    raise ValueError("bad escape")
                buf.append(s[j + 1])
                j += 2
                continue
            if c == '"':
                return "".join(buf), j + 1
            if ord(c) < 0x20 or ord(c) > 0x7E:
                raise ValueError("bad char in string")
            buf.append(c)
            j += 1
        raise ValueError("unterminated string")

    def parse_bare(j):
        if j >= n:
            raise ValueError("missing value")
        c = s[j]
        if c == '"':
            return parse_string(j)
        if c == "?":
            if j + 1 < n and s[j + 1] in "01":
                return s[j + 1] == "1", j + 2
            raise ValueError("bad boolean")
        m = re.compile(r"-?[0-9]{1,15}(\.[0-9]{1,3})?").match(s, j)
        if m:
            return (float(m.group(0)) if m.group(1) else int(m.group(0))), m.end()
        m = re.compile(r"[A-Za-z*][!#$%&'*+\-.^_`|~0-9A-Za-z:/]*").match(s, j)
        if m:
            return m.group(0), m.end()
        raise ValueError("bad item")

    def skip_params(j):
        while j < n and s[j] == ";":
            j = skip_ows(j + 1)
            m = _KEY.match(s, j)
            if not m:
                raise ValueError("bad param key")
            j = m.end()
            if j < n and s[j] == "=":
                _, j = parse_bare(j + 1)
        return j

    i = skip_ows(i)
    if i >= n:
        raise ValueError("empty")
    while i < n:
        m = _KEY.match(s, i)
        if not m:
            raise ValueError("bad key")
        key = m.group(0)
        i = m.end()
        if i < n and s[i] == "=":
            if i + 1 < n and s[i + 1] == "(":
                raise ValueError("inner lists not supported here")
            val, i = parse_bare(i + 1)
        else:
            val = True
        i = skip_params(i)
        out[key] = val
        i = skip_ows(i)
        if i >= n:
            break
        if s[i] != ",":
            raise ValueError("expected comma")
        i = skip_ows(i + 1)
        if i >= n:
            raise ValueError("trailing comma")
    return out


# ---------------------------------------------------------------- helpers
def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def identity(qu):
    """Machine identity of a unit descriptor; None (absent) is the default each identity."""
    if qu is None:
        return DEFAULT_IDENTITY
    return (qu["unit"], qu.get("scale", 0))


def validate_quantity_unit(qu, where):
    if not isinstance(qu, dict):
        raise Invalid(f"{where}: quantity_unit not an object")
    if not isinstance(qu.get("unit"), str):
        raise Invalid(f"{where}: quantity_unit.unit required")
    if not isinstance(qu.get("display_text"), str):
        raise Invalid(f"{where}: quantity_unit.display_text required")
    if "scale" in qu:
        if not _is_int(qu["scale"]) or not 0 <= qu["scale"] <= 15:
            raise Invalid(f"{where}: scale out of range")
    if qu["unit"] == "C62" and qu.get("scale", 0) != 0:
        raise Invalid(f"{where}: C62 requires scale 0")
    if "increment" in qu and (not _is_int(qu["increment"]) or qu["increment"] < 1):
        raise Invalid(f"{where}: increment must be a positive integer")


def line_amount(price, quantity, scale):
    """price x quantity x 10^-scale, exact, rounded once at the line. CHOICE: half-up (the spec's 118.5 -> 119)."""
    v = Decimal(price) * Decimal(quantity) / (Decimal(10) ** scale)
    r = int(v.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if abs(r) > MAX_INT:
        raise ProtocolError(500, None, "amount out of range")
    return r


# ---------------------------------------------------------------- Business
class CartBusiness:
    """catalog: {item_id: {"title", "price", optional "quantity_unit", optional "stock" (None = unlimited),
    optional "available" (default True), optional "components": [{"item_id", "quantity"}]}}"""

    def __init__(self, catalog, fetch_profile, version="2026-01-23", supported_versions=None,
                 currency="USD", base_url="https://business.example.com", now=None):
        self.catalog = catalog
        self.fetch_profile = fetch_profile
        self.version = version
        self.supported_versions = dict(supported_versions or {})
        self.currency = currency
        self.base_url = base_url.rstrip("/")
        self.now = now or "2026-01-01T00:00:00Z"
        self.carts = {}
        self.idem = {}
        self._cart_seq = 0
        self._line_seq = 0

    # ---------------------------------------------------------- profile
    def business_profile(self):
        ucp = {
            "version": self.version,
            "services": {"dev.ucp.shopping": [{
                "version": self.version,
                "spec": f"https://ucp.dev/{self.version}/specification/overview",
                "transport": "rest",
                "schema": f"https://ucp.dev/{self.version}/services/shopping/rest.openapi.json",
                "endpoint": self.base_url + "/ucp/v1",
            }]},
            "capabilities": {CART_CAP: [{
                "version": self.version,
                "spec": f"https://ucp.dev/{self.version}/specification/shopping/cart",
                "schema": f"https://ucp.dev/{self.version}/schemas/shopping/cart.json",
            }]},
            "payment_handlers": {},
        }
        if self.supported_versions:
            ucp["supported_versions"] = self.supported_versions
        return {"ucp": ucp}

    @property
    def continue_url(self):
        return self.base_url + "/"

    # ---------------------------------------------------------- negotiation
    def negotiate(self, headers):
        """Returns (protocol_version, active_capabilities) or raises ProtocolError.
        Returns (version, None) when the intersection has no cart (capabilities_incompatible, a business outcome)."""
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
        # CHOICE: this Business serves only its current profile; a supported older version would need its own
        # profile, which this reader does not model, so it negotiates the cart at the platform's version only if
        # that is the current version.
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
        if CART_CAP not in active:
            return pv, None
        return pv, active

    # ---------------------------------------------------------- envelopes
    def error_response(self, version, code, content, capabilities=None, severity="unrecoverable"):
        ucp = {"version": version, "status": "error"}
        if capabilities is not None:
            ucp["capabilities"] = capabilities
        return {"ucp": ucp,
                "messages": [{"type": "error", "code": code, "content": content, "severity": severity}],
                "continue_url": self.continue_url}

    def render(self, cart, version, active, messages=None):
        lines = []
        for li in cart["line_items"]:
            item = {"id": li["item_id"], "title": li["title"], "price": li["price"]}
            if li["quantity_unit"] is not None and identity(li["quantity_unit"]) != DEFAULT_IDENTITY:
                item["quantity_unit"] = dict(li["quantity_unit"])
            out = {"id": li["id"], "item": item, "quantity": li["quantity"], "totals": [dict(t) for t in li["totals"]]}
            if li.get("parent_id"):
                out["parent_id"] = li["parent_id"]
            lines.append(out)
        subtotal = sum(li["amount"] for li in cart["line_items"] if not li.get("parent_id"))
        body = {
            "ucp": {"version": version, "status": "success", "capabilities": active},
            "id": cart["id"],
            "line_items": lines,
            "currency": self.currency,
            "totals": [{"type": "subtotal", "amount": subtotal},
                       {"type": "total", "amount": subtotal,
                        "display_text": "Estimated total (taxes calculated at checkout)"}],
            "continue_url": f"{self.base_url}/cart?cart={cart['id']}",
        }
        for k in ("context", "buyer"):
            if cart.get(k) is not None:
                body[k] = cart[k]
        if messages:
            body["messages"] = messages
        return body

    # ---------------------------------------------------------- line items
    def _new_line_id(self):
        self._line_seq += 1
        return f"li_{self._line_seq}"

    def _price_line(self, item_id, quantity, qu, line_id):
        p = self.catalog[item_id]
        scale = identity(qu)[1]
        amount = line_amount(p["price"], quantity, scale)
        li = {"id": line_id, "item_id": item_id, "title": p["title"], "price": p["price"],
              "quantity_unit": qu, "quantity": quantity, "amount": amount,
              "totals": [{"type": "subtotal", "amount": amount}, {"type": "total", "amount": amount}]}
        out = [li]
        for comp in p.get("components", []):
            c = self.catalog[comp["item_id"]]
            out.append({"id": self._new_line_id(), "item_id": comp["item_id"], "title": c["title"], "price": 0,
                        "quantity_unit": c.get("quantity_unit"), "quantity": comp["quantity"] * quantity,
                        "amount": 0, "parent_id": line_id, "totals": []})
        return out

    def _resolve_lines(self, req_lines, previous, op):
        """Apply a full replacement of top-level line_items. Returns (lines, messages, any_requested, any_created)."""
        prev_by_id = {li["id"]: li for li in previous if not li.get("parent_id")}
        result, messages, pending = [], [], []
        requested = 0
        used_ids = set()
        for idx, rl in enumerate(req_lines):
            if rl.get("parent_id") is not None:
                continue  # Submission: ignore schema-valid component lines on update (and create).
            requested += 1
            item_id = rl["item"]["id"]
            qty = rl["quantity"]
            asserted = rl["item"].get("quantity_unit")
            rid = rl.get("id") if op == "update" else None
            prev = prev_by_id.get(rid) if rid is not None and rid not in used_ids else None
            p = self.catalog.get(item_id)
            if p is None or not p.get("available", True):
                pending.append(("drop", prev, {"type": "error", "code": "item_unavailable", "severity": "recoverable",
                                               "content": f"Item {item_id} cannot be purchased."}))
                continue
            authoritative = p.get("quantity_unit")
            if asserted is not None and identity(asserted) != identity(authoritative):
                # CHOICE: this Business never converts; it rejects recoverably and names the authoritative basis.
                basis = (authoritative or {"unit": "C62", "display_text": "each"})
                pending.append(("keep", prev, {"type": "error", "code": "quantity_unit_mismatch",
                                               "severity": "recoverable", "field": "item.quantity_unit",
                                               "content": f"Item {item_id} is sold by {basis['display_text']} "
                                                          f"({basis['unit']}, scale {identity(authoritative)[1]})."}))
                continue
            stock = p.get("stock")
            if stock is not None and qty > stock:
                # CHOICE: insufficient stock is out_of_stock (recoverable); the line is not created or not changed.
                pending.append(("keep", prev, {"type": "error", "code": "out_of_stock", "severity": "recoverable",
                                               "field": "quantity",
                                               "content": f"Item {item_id}: only {stock} available."}))
                continue
            # CHOICE: off-increment quantities are accepted as requested (the Business MAY accept them).
            if prev is not None and prev["item_id"] == item_id:
                line_id = rid
            else:
                line_id = self._new_line_id()
            used_ids.add(line_id)
            pending.append(("ok", self._price_line(item_id, qty, authoritative, line_id), None))
        for kind, payload, msg in pending:
            if kind == "ok":
                result.extend(payload)
            elif kind == "keep" and payload is not None:
                # On update, a rejected line remains at its previous authoritative state.
                kept = self._price_line(payload["item_id"], payload["quantity"], payload["quantity_unit"],
                                        payload["id"])
                start = len(result)
                result.extend(kept)
                field = msg.pop("field")
                msg["path"] = f"$.line_items[{start}].{field}"
                messages.append(msg)
            else:
                msg.pop("field", None)
                messages.append(msg)
        return result, messages, requested

    # ---------------------------------------------------------- request validation
    def parse_body(self, body_bytes, op):
        try:
            obj = json.loads(body_bytes.decode("utf-8")) if body_bytes else None
        except (ValueError, UnicodeDecodeError):
            raise Invalid("body is not valid JSON")
        if not isinstance(obj, dict):
            raise Invalid("body is not a JSON object")
        if op == "cancel":
            return obj
        lis = obj.get("line_items")
        if not isinstance(lis, list):
            raise Invalid("line_items is required and must be an array")
        for i, li in enumerate(lis):
            w = f"line_items[{i}]"
            if not isinstance(li, dict):
                raise Invalid(f"{w} not an object")
            if not isinstance(li.get("item"), dict) or not isinstance(li["item"].get("id"), str):
                raise Invalid(f"{w}.item.id required")
            q = li.get("quantity")
            if not _is_int(q) or not 1 <= q <= MAX_INT:
                raise Invalid(f"{w}.quantity must be an integer in [1, 2^53-1]")
            if "quantity_unit" in li["item"]:
                validate_quantity_unit(li["item"]["quantity_unit"], w)
            if "id" in li and not isinstance(li["id"], str):
                raise Invalid(f"{w}.id must be a string")
            if "parent_id" in li and not isinstance(li["parent_id"], str):
                raise Invalid(f"{w}.parent_id must be a string")
        for k in ("context", "buyer", "signals", "attribution"):
            if k in obj and not isinstance(obj[k], dict):
                raise Invalid(f"{k} must be an object")
        return obj

    # ---------------------------------------------------------- operations
    def op_create(self, req, version, active):
        lines, messages, requested = self._resolve_lines(req["line_items"], [], "create")
        if requested > 0 and not lines:
            # CHOICE: when no requested line can be created, return an error response, no cart resource.
            code = "out_of_stock" if any(m["code"] == "out_of_stock" for m in messages) else messages[0]["code"]
            return 200, self.error_response(version, code, "None of the requested items can be added to a cart.",
                                            active)
        self._cart_seq += 1
        cart = {"id": f"cart_{self._cart_seq}", "line_items": lines,
                "context": req.get("context"), "buyer": req.get("buyer")}
        self.carts[cart["id"]] = cart
        return 201, self.render(cart, version, active, messages)

    def op_get(self, cart_id, version, active):
        cart = self.carts.get(cart_id)
        if cart is None:
            return 200, self.error_response(version, "not_found", "Cart not found or has expired", active)
        return 200, self.render(cart, version, active)

    def op_update(self, cart_id, req, version, active):
        cart = self.carts.get(cart_id)
        if cart is None:
            return 200, self.error_response(version, "not_found", "Cart not found or has expired", active)
        lines, messages, _ = self._resolve_lines(req["line_items"], cart["line_items"], "update")
        cart["line_items"] = lines
        cart["context"] = req.get("context")
        cart["buyer"] = req.get("buyer")
        return 200, self.render(cart, version, active, messages)

    def op_cancel(self, cart_id, version, active):
        cart = self.carts.pop(cart_id, None)
        if cart is None:
            return 200, self.error_response(version, "not_found", "Cart not found or has expired", active)
        return 200, self.render(cart, version, active)

    # ---------------------------------------------------------- dispatch
    def handle(self, method, path, headers, body_bytes=b""):
        try:
            return self._handle(method, path, headers or {}, body_bytes or b"")
        except ProtocolError as e:
            body = None
            if e.code is not None:
                body = {"code": e.code, "content": e.content}
                if e.continue_url:
                    body["continue_url"] = e.continue_url
            return e.status, {"Content-Type": "application/json"}, body

    def _handle(self, method, path, headers, body_bytes):
        path = path.split("?", 1)[0]
        if method == "GET" and path == "/.well-known/ucp":
            return 200, {"Content-Type": "application/json"}, self.business_profile()
        m_cart = re.fullmatch(r"/carts/([^/]+)", path)
        m_cancel = re.fullmatch(r"/carts/([^/]+)/cancel", path)
        if method == "POST" and path == "/carts":
            op, cart_id = "create", None
        elif method == "GET" and m_cart:
            op, cart_id = "get", m_cart.group(1)
        elif method == "PUT" and m_cart:
            op, cart_id = "update", m_cart.group(1)
        elif method == "POST" and m_cancel:
            op, cart_id = "cancel", m_cancel.group(1)
        else:
            raise ProtocolError(404, None)

        version, active = self.negotiate(headers)

        idem_key = None
        if op != "get":
            for k, v in headers.items():
                if k.lower() == "idempotency-key":
                    idem_key = v
            if idem_key is not None:
                digest = hashlib.sha256(body_bytes).hexdigest()
                slot = (op, cart_id, idem_key)  # CHOICE: uniqueness is per operation type (and target cart).
                hit = self.idem.get(slot)
                if hit is not None:
                    if hit[0] != digest:
                        raise ProtocolError(409, "idempotency_conflict",
                                            "Idempotency-Key reused with a different payload")
                    return hit[1]

        if active is None:
            result = 200, {"Content-Type": "application/json"}, self.error_response(
                version, "capabilities_incompatible", "No compatible capabilities in the intersection", {})
        else:
            if op == "get":
                status, body = self.op_get(cart_id, version, active)
            else:
                try:
                    req = self.parse_body(body_bytes, op)
                except Invalid as e:
                    # CHOICE: a schema-invalid request is a 400 protocol error, not a business outcome.
                    raise ProtocolError(400, "invalid_request", str(e))
                if op == "create":
                    status, body = self.op_create(req, version, active)
                elif op == "update":
                    status, body = self.op_update(cart_id, req, version, active)
                else:
                    status, body = self.op_cancel(cart_id, version, active)
            result = status, {"Content-Type": "application/json"}, body
        if idem_key is not None:
            self.idem[(op, cart_id, idem_key)] = (hashlib.sha256(body_bytes).hexdigest(), result)
        return result

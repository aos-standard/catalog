#!/usr/bin/env python3
"""A minimal MCP authorization server (metadata, authorization endpoint, token endpoint), in-process, written from:
MCP specification 2025-11-25 basic/authorization (authorization-server parts) and draft-ietf-oauth-v2-1-13
(sections 2-4: client registration and authentication, authorization and token endpoints, authorization code grant,
errors). RFC 8414 and RFC 8707 were not fetched; where metadata fields or the resource parameter need them, the
reading is marked. No conformance scenario check was read before freezing, apart from the interface noted in FREEZE.txt.

handle(method, url, headers, body) -> (status, headers, body). The resource owner is taken as already authenticated
and consenting (R1).
"""
import base64
import hashlib
import json
import secrets
import time
from urllib.parse import parse_qsl, urlencode, urlsplit

ISSUER = "https://as.example"
CLIENTS = {
    # client_id: {"secret": str|None, "redirect_uris": [..]}
    "public-client": {"secret": None, "redirect_uris": ["http://localhost:3000/callback"]},
    "confidential-client": {"secret": "s3cret", "redirect_uris": ["http://localhost:3000/callback"]},
}
CODE_TTL = 600            # "maximum authorization code lifetime of 10 minutes is RECOMMENDED"
UNRESERVED = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


class State:
    def __init__(self):
        self.codes = {}       # code -> record
        self.tokens = {}      # token -> record


STATE = State()


def metadata():
    # R2: RFC 8414 not read; fields chosen from OAuth 2.1 and the MCP text (PKCE support MUST be advertised)
    return {"issuer": ISSUER,
            "authorization_endpoint": ISSUER + "/authorize",
            "token_endpoint": ISSUER + "/token",
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": ["none", "client_secret_basic", "client_secret_post"],
            "authorization_response_iss_parameter_supported": True}


def _json(status, obj, extra=None):
    h = {"Content-Type": "application/json", "Cache-Control": "no-store"}
    h.update(extra or {})
    return status, h, json.dumps(obj).encode()


def _params(pairs):
    """Duplicate parameters are an error; empty values are treated as absent (OAuth 2.1 section 3)."""
    out, dup = {}, set()
    for k, v in pairs:
        if v == "":
            continue
        if k in out:
            dup.add(k)
        out[k] = v
    return out, dup


def _redirect_ok(registered, given):
    if given in registered:
        return True
    # loopback exception: exact match except the port
    g = urlsplit(given)
    for r in registered:
        rr = urlsplit(r)
        if rr.hostname in ("localhost", "127.0.0.1", "::1") and g.scheme == rr.scheme == "http" and \
                g.hostname == rr.hostname and g.path == rr.path and g.query == rr.query and not g.fragment:
            return True        # R3: "localhost" treated as a loopback host like 127.0.0.1 and [::1]
    return False


def _redirect(uri, params):
    sep = "&" if urlsplit(uri).query else "?"
    return 302, {"Location": uri + sep + urlencode(params), "Cache-Control": "no-store"}, b""


def authorize(query):
    p, dup = _params(parse_qsl(query, keep_blank_values=True))
    cid = p.get("client_id")
    client = CLIENTS.get(cid) if cid and "client_id" not in dup else None
    if client is None:
        return 400, {"Content-Type": "text/plain"}, b"invalid client_id"       # no redirect
    ruri = p.get("redirect_uri")
    if "redirect_uri" in dup:
        return 400, {"Content-Type": "text/plain"}, b"redirect_uri repeated"
    if ruri is None:
        if len(client["redirect_uris"]) != 1:
            return 400, {"Content-Type": "text/plain"}, b"redirect_uri required"
        ruri = client["redirect_uris"][0]
    elif not _redirect_ok(client["redirect_uris"], ruri):
        return 400, {"Content-Type": "text/plain"}, b"redirect_uri not registered"
    state = p.get("state")

    def err(code, desc):
        q = {"error": code, "error_description": desc, "iss": ISSUER}
        if state is not None:
            q["state"] = state
        return _redirect(ruri, q)
    if dup:
        return err("invalid_request", "parameter repeated: " + ",".join(sorted(dup)))
    rt = p.get("response_type")
    if rt is None:
        return err("invalid_request", "response_type missing")
    if rt != "code":
        return err("unsupported_response_type", "only code")
    cc = p.get("code_challenge")
    ccm = p.get("code_challenge_method", "plain")
    if cc is None:
        return err("invalid_request", "code_challenge required")      # R4: required for every client
    if ccm != "S256":
        return err("invalid_request", "code_challenge_method not supported")
    if not (43 <= len(cc) <= 128 and set(cc) <= UNRESERVED):
        return err("invalid_request", "code_challenge malformed")
    code = secrets.token_urlsafe(32)
    STATE.codes[code] = {"client_id": cid, "redirect_uri": ruri, "redirect_given": "redirect_uri" in p,
                         "challenge": cc, "method": ccm, "scope": p.get("scope"), "resource": p.get("resource"),
                         "iat": time.time(), "used": False, "tokens": []}
    q = {"code": code, "iss": ISSUER}
    if state is not None:
        q["state"] = state
    return _redirect(ruri, q)


def _client_auth(headers, form):
    """Returns (client_id, error_response or None)."""
    basic = None
    auth = next((v for k, v in headers.items() if k.lower() == "authorization"), None)
    if auth and auth.split(" ", 1)[0].lower() == "basic":
        try:
            raw = base64.b64decode(auth.split(" ", 1)[1]).decode()
            from urllib.parse import unquote
            u, s = raw.split(":", 1)
            basic = (unquote(u), unquote(s))
        except Exception:
            return None, _json(401, {"error": "invalid_client"}, {"WWW-Authenticate": 'Basic realm="token"'})
    post = form.get("client_secret")
    if basic and post:
        return None, _json(400, {"error": "invalid_request", "error_description": "more than one client authentication method"})
    if basic:
        c = CLIENTS.get(basic[0])
        if c is None or c["secret"] is None or not secrets.compare_digest(c["secret"], basic[1]):
            return None, _json(401, {"error": "invalid_client"}, {"WWW-Authenticate": 'Basic realm="token"'})
        if "client_id" in form and form["client_id"] != basic[0]:
            return None, _json(400, {"error": "invalid_request", "error_description": "client_id mismatch"})
        return basic[0], None
    cid = form.get("client_id")
    c = CLIENTS.get(cid) if cid else None
    if c is None:
        return None, _json(400, {"error": "invalid_client"})
    if post:
        if c["secret"] is None or not secrets.compare_digest(c["secret"], post):
            return None, _json(400, {"error": "invalid_client"})
        return cid, None
    if c["secret"] is not None:
        return None, _json(400, {"error": "invalid_client", "error_description": "confidential client must authenticate"})
    return cid, None


def token(headers, body):
    ct = next((v for k, v in headers.items() if k.lower() == "content-type"), "")
    if ct.split(";")[0].strip().lower() != "application/x-www-form-urlencoded":
        return _json(400, {"error": "invalid_request", "error_description": "form encoding required"})
    form, dup = _params(parse_qsl(body.decode("utf-8", "replace"), keep_blank_values=True))
    if dup:
        return _json(400, {"error": "invalid_request", "error_description": "parameter repeated"})
    gt = form.get("grant_type")
    if gt is None:
        return _json(400, {"error": "invalid_request", "error_description": "grant_type missing"})
    cid, e = _client_auth(headers, form)
    if e:
        return e
    if gt != "authorization_code":
        return _json(400, {"error": "unsupported_grant_type"})
    code = form.get("code")
    if code is None:
        return _json(400, {"error": "invalid_request", "error_description": "code missing"})
    rec = STATE.codes.get(code)
    if rec is None or time.time() - rec["iat"] > CODE_TTL:
        return _json(400, {"error": "invalid_grant"})
    if rec["used"]:
        for t in rec["tokens"]:
            STATE.tokens.pop(t, None)           # SHOULD revoke tokens issued from the code
        return _json(400, {"error": "invalid_grant", "error_description": "code already used"})
    if rec["client_id"] != cid:
        return _json(400, {"error": "invalid_grant", "error_description": "code issued to another client"})
    if "redirect_uri" in form and form["redirect_uri"] != rec["redirect_uri"]:
        return _json(400, {"error": "invalid_grant", "error_description": "redirect_uri mismatch"})   # R5
    cv = form.get("code_verifier")
    if cv is None:
        return _json(400, {"error": "invalid_request", "error_description": "code_verifier missing"})
    if not (43 <= len(cv) <= 128 and set(cv) <= UNRESERVED):
        return _json(400, {"error": "invalid_grant", "error_description": "code_verifier malformed"})  # R6
    if b64u(hashlib.sha256(cv.encode("ascii")).digest()) != rec["challenge"]:
        return _json(400, {"error": "invalid_grant", "error_description": "PKCE verification failed"})
    rec["used"] = True
    at = secrets.token_urlsafe(32)
    STATE.tokens[at] = {"client_id": cid, "scope": rec["scope"], "resource": rec["resource"], "exp": time.time() + 3600}
    rec["tokens"].append(at)
    out = {"access_token": at, "token_type": "Bearer", "expires_in": 3600}
    if rec["scope"]:
        out["scope"] = rec["scope"]
    return _json(200, out)


def handle(method, url, headers, body=b""):
    u = urlsplit(url)
    path = u.path
    if path in ("/.well-known/oauth-authorization-server", "/.well-known/openid-configuration"):
        if method != "GET":
            return 405, {"Allow": "GET"}, b""
        return _json(200, metadata())
    if path == "/authorize":
        if method == "GET":
            return authorize(u.query)
        if method == "POST":
            return authorize(body.decode("utf-8", "replace"))
        return 405, {"Allow": "GET, POST"}, b""
    if path == "/token":
        if method != "POST":
            return 405, {"Allow": "POST"}, b""
        return token(headers, body)
    return 404, {}, b""

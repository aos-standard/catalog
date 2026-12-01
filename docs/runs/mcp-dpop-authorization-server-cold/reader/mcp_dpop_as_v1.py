#!/usr/bin/env python3
"""The authorization server of mcp-authorization-server-cold (mcp_as_v1.py) with DPoP added. The DPoP part is written
from the MCP DPoP extension text and the source of draft-ietf-oauth-dpop-16 (the draft that became RFC 9449; the RFC
itself was not fetched): sections 4, 5, 6.1, 8, 10 and parts of 11. Readings the text leaves open are marked D1..D12.
The base is written from:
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
import re
import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature, encode_dss_signature

ISSUER = "https://as.example"
CLIENTS = {
    # client_id: {"secret": str|None, "redirect_uris": [..]}
    "public-client": {"secret": None, "redirect_uris": ["http://localhost:3000/callback"]},
    "confidential-client": {"secret": "s3cret", "redirect_uris": ["http://localhost:3000/callback"]},
}
DPOP_ALGS = ["ES256", "RS256", "PS256"]        # D1: the three algorithms in the extension's metadata example
DPOP_WINDOW = 300                              # D2: the extension sets +/-5 minutes for MCP servers; used here too
REQUIRE_NONCE = False                          # section 8: an AS MAY require a nonce; off unless the caller sets it
ACCESS_KEY = ec.generate_private_key(ec.SECP256R1())
CODE_TTL = 600            # "maximum authorization code lifetime of 10 minutes is RECOMMENDED"
UNRESERVED = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


class State:
    def __init__(self):
        self.codes = {}       # code -> record
        self.tokens = {}      # token -> record
        self.refresh = {}     # refresh token -> record
        self.jtis = {}        # (htu, sha256(jti)) -> last second at which the proof could still be accepted
        self.nonces = {}      # nonce -> issued at


STATE = State()


def metadata():
    # R2: RFC 8414 not read; fields chosen from OAuth 2.1 and the MCP text (PKCE support MUST be advertised)
    return {"issuer": ISSUER,
            "authorization_endpoint": ISSUER + "/authorize",
            "token_endpoint": ISSUER + "/token",
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "dpop_signing_alg_values_supported": list(DPOP_ALGS),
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


# ---------------------------------------------------------------- DPoP

class ProofError(Exception):
    def __init__(self, desc, code="invalid_dpop_proof"):
        Exception.__init__(self, desc)
        self.code = code


def _unb64u(t):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", t) or len(t) % 4 == 1:
        raise ProofError("not base64url")
    raw = base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))
    if b64u(raw) != t:
        raise ProofError("non-canonical base64url")
    return raw


def _obj(raw):
    def pairs(kv):
        d = dict(kv)
        if len(d) != len(kv):
            raise ProofError("duplicate JSON member")
        return d
    try:
        v = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)
    except ValueError:
        raise ProofError("not JSON")
    if not isinstance(v, dict):
        raise ProofError("not a JSON object")
    return v


def jkt(jwk):
    """RFC 7638 SHA-256 thumbprint (required members only, lexicographic order)."""
    names = {"EC": ("crv", "kty", "x", "y"), "RSA": ("e", "kty", "n")}[jwk["kty"]]
    return b64u(hashlib.sha256(json.dumps({k: jwk[k] for k in names}, separators=(",", ":")).encode()).digest())


def _public_key(jwk, alg):
    if not isinstance(jwk, dict):
        raise ProofError("jwk missing")
    if any(k in jwk for k in ("d", "p", "q", "dp", "dq", "qi", "oth", "k")):
        raise ProofError("jwk contains a private key")
    want = "EC" if alg == "ES256" else "RSA"
    if jwk.get("kty") != want or not all(isinstance(jwk.get(k), str) for k in (("x", "y") if want == "EC" else ("n", "e"))):
        raise ProofError("jwk does not fit alg")
    try:
        if want == "EC":
            x, y = _unb64u(jwk["x"]), _unb64u(jwk["y"])
            if jwk.get("crv") != "P-256" or len(x) != 32 or len(y) != 32:
                raise ProofError("jwk is not a P-256 key")
            return ec.EllipticCurvePublicNumbers(int.from_bytes(x, "big"), int.from_bytes(y, "big"), ec.SECP256R1()).public_key()
        n = int.from_bytes(_unb64u(jwk["n"]), "big")
        if n.bit_length() < 2048:
            raise ProofError("RSA key too small")                 # D3: local policy
        return rsa.RSAPublicNumbers(int.from_bytes(_unb64u(jwk["e"]), "big"), n).public_key()
    except ValueError:
        raise ProofError("jwk is not a valid key")


def _verify(key, alg, sig, data):
    try:
        if alg == "ES256":
            if len(sig) != 64:
                raise ProofError("bad signature length")
            key.verify(encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")), data,
                       ec.ECDSA(hashes.SHA256()))
        elif alg == "RS256":
            key.verify(sig, data, padding.PKCS1v15(), hashes.SHA256())
        else:
            key.verify(sig, data, padding.PSS(padding.MGF1(hashes.SHA256()), 32), hashes.SHA256())
    except InvalidSignature:
        raise ProofError("signature does not verify")


def norm_htu(uri):
    """Drop query and fragment; syntax-based and scheme-based normalization (RFC 3986 6.2.2, 6.2.3)."""
    if not isinstance(uri, str):
        raise ProofError("htu missing")
    try:
        u = urlsplit(uri)
        port = u.port
    except ValueError:
        raise ProofError("htu malformed")
    if not u.scheme or not u.hostname or u.username is not None:
        raise ProofError("htu is not an absolute URI")
    scheme = u.scheme.lower()
    host = u.hostname.lower()
    if ":" in host:
        host = "[" + host + "]"
    if port is not None and port != {"https": 443, "http": 80}.get(scheme):
        host += ":%d" % port

    def pct(m):
        c = chr(int(m.group(1), 16))
        return c if c in UNRESERVED else m.group(0).upper()
    path = re.sub(r"%([0-9A-Fa-f]{2})", pct, u.path)
    segs = []
    parts = path.split("/")
    for i, seg in enumerate(parts):
        if seg in (".", ".."):
            if seg == ".." and len(segs) > 1:
                segs.pop()
            if i == len(parts) - 1:
                segs.append("")
        else:
            segs.append(seg)
    return urlunsplit((scheme, host, "/".join(segs) or "/", "", ""))


def new_nonce():
    n = secrets.token_urlsafe(24)
    STATE.nonces[n] = time.time()
    return n


def check_proof(values, method, url):
    """Section 4.3. values: every DPoP header field value. Returns the JWK thumbprint."""
    if len(values) != 1:
        raise ProofError("more than one DPoP header")
    parts = values[0].strip(" \t").split(".")
    if len(parts) != 3:
        raise ProofError("not a JWT")
    head, claims, sig = _obj(_unb64u(parts[0])), _obj(_unb64u(parts[1])), _unb64u(parts[2])
    if head.get("typ") != "dpop+jwt":                             # D4: compared exactly
        raise ProofError("typ is not dpop+jwt")
    if head.get("alg") not in DPOP_ALGS:
        raise ProofError("alg not supported")
    if "crit" in head:
        raise ProofError("crit not understood")                   # D5: RFC 7515 rule, no extensions supported
    key = _public_key(head.get("jwk"), head["alg"])
    _verify(key, head["alg"], sig, (parts[0] + "." + parts[1]).encode("ascii"))
    if not isinstance(claims.get("jti"), str) or not claims["jti"]:
        raise ProofError("jti missing")
    if len(claims["jti"]) > 512:
        raise ProofError("jti too large")                         # D6: section 11.1 "unnecessarily large"
    if claims.get("htm") != method:
        raise ProofError("htm does not match")
    htu = norm_htu(url)
    if norm_htu(claims.get("htu")) != htu:
        raise ProofError("htu does not match")
    iat = claims.get("iat")
    now = time.time()
    if isinstance(iat, bool) or not isinstance(iat, (int, float)):
        raise ProofError("iat missing")
    if not abs(now - iat) <= DPOP_WINDOW:
        raise ProofError("iat outside the window")
    nonce = claims.get("nonce")
    if nonce is None and REQUIRE_NONCE:
        raise ProofError("nonce required", "use_dpop_nonce")
    if nonce is not None and not (isinstance(nonce, str) and now - STATE.nonces.get(nonce, -1e12) <= DPOP_WINDOW):
        raise ProofError("nonce not recognised", "use_dpop_nonce")  # D7: checked whenever a nonce is present
    seen = (htu, hashlib.sha256(claims["jti"].encode("utf-8", "surrogatepass")).hexdigest())
    for k in [k for k, until in STATE.jtis.items() if until < now]:
        del STATE.jtis[k]
    if seen in STATE.jtis:
        raise ProofError("jti already used")                      # D8: section 11.1 allows this, does not require it
    STATE.jtis[seen] = iat + DPOP_WINDOW
    return jkt(head["jwk"])


def _access_token(cid, scope, resource, bound):
    """D9: the access token is a JWT, so cnf.jkt can be read from it (section 6.1)."""
    now = int(time.time())
    c = {"iss": ISSUER, "sub": "user", "client_id": cid, "iat": now, "exp": now + 3600, "jti": secrets.token_urlsafe(16)}
    if resource:
        c["aud"] = resource
    if scope:
        c["scope"] = scope
    if bound:
        c["cnf"] = {"jkt": bound}
    h = {"typ": "at+jwt", "alg": "ES256"}
    data = b64u(json.dumps(h).encode()) + "." + b64u(json.dumps(c).encode())
    a, b = decode_dss_signature(ACCESS_KEY.sign(data.encode(), ec.ECDSA(hashes.SHA256())))
    return data + "." + b64u(a.to_bytes(32, "big") + b.to_bytes(32, "big"))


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
    dj = p.get("dpop_jkt")
    if dj is not None and not re.fullmatch(r"[A-Za-z0-9_-]{43}", dj):
        return err("invalid_request", "dpop_jkt malformed")       # D10
    code = secrets.token_urlsafe(32)
    STATE.codes[code] = {"dpop_jkt": dj, "client_id": cid, "redirect_uri": ruri, "redirect_given": "redirect_uri" in p,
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


def token(headers, body, dpop=(), url=""):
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
    if gt not in ("authorization_code", "refresh_token"):
        return _json(400, {"error": "unsupported_grant_type"})
    bound = None
    if dpop:
        try:
            bound = check_proof(dpop, "POST", url)                # D11: before the grant, so a bad proof spends no code
        except ProofError as e:
            extra = {"DPoP-Nonce": new_nonce()} if e.code == "use_dpop_nonce" else None
            return _json(400, {"error": e.code, "error_description": str(e)}, extra)
    elif CLIENTS[cid].get("dpop_bound_access_tokens"):
        return _json(400, {"error": "invalid_dpop_proof", "error_description": "this client must use DPoP"})
    if gt == "refresh_token":
        return _refresh(cid, form, bound)
    code = form.get("code")
    if code is None:
        return _json(400, {"error": "invalid_request", "error_description": "code missing"})
    rec = STATE.codes.get(code)
    if rec is None or time.time() - rec["iat"] > CODE_TTL:
        return _json(400, {"error": "invalid_grant"})
    if rec["used"]:
        for t in rec["tokens"]:
            STATE.tokens.pop(t, None)
            STATE.refresh.pop(t, None)          # SHOULD revoke tokens issued from the code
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
    if rec["dpop_jkt"] is not None and rec["dpop_jkt"] != bound:
        return _json(400, {"error": "invalid_grant", "error_description": "dpop_jkt does not match"})   # D12: error code
    rec["used"] = True
    rt = None
    if bound or CLIENTS[cid]["secret"] is not None:               # a public client gets a refresh token only if bound
        rt = secrets.token_urlsafe(32)
        STATE.refresh[rt] = {"client_id": cid, "scope": rec["scope"], "resource": rec["resource"],
                             "jkt": bound if CLIENTS[cid]["secret"] is None else None}
    return _issue(cid, rec["scope"], rec["resource"], bound, rt, rec["tokens"])


def _issue(cid, scope, resource, bound, rt, issued):
    at = _access_token(cid, scope, resource, bound)
    STATE.tokens[at] = {"client_id": cid, "scope": scope, "resource": resource, "exp": time.time() + 3600, "jkt": bound}
    issued.append(at)
    out = {"access_token": at, "token_type": "DPoP" if bound else "Bearer", "expires_in": 3600}
    if rt:
        out["refresh_token"] = rt
        issued.append(rt)
    if scope:
        out["scope"] = scope
    return _json(200, out)


def _refresh(cid, form, bound):
    rt = form.get("refresh_token")
    if rt is None:
        return _json(400, {"error": "invalid_request", "error_description": "refresh_token missing"})
    rec = STATE.refresh.get(rt)
    if rec is None or rec["client_id"] != cid:
        return _json(400, {"error": "invalid_grant"})
    if rec["jkt"] is not None and rec["jkt"] != bound:
        return _json(400, {"error": "invalid_grant", "error_description": "refresh token bound to another key"})
    return _issue(cid, rec["scope"], rec["resource"], bound, None, [])


def handle(method, url, headers, body=b""):
    """headers: a dict, or a list of pairs when a header field is repeated."""
    pairs = list(headers.items()) if isinstance(headers, dict) else list(headers)
    dpop = [v for k, v in pairs if k.lower() == "dpop"]
    headers = dict(pairs)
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
        return token(headers, body, dpop, ISSUER + u.path)
    return 404, {}, b""

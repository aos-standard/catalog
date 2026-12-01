#!/usr/bin/env python3
"""The three checks of modelcontextprotocol/conformance#610 at 25c0430e (authorization-endpoint-probes.ts),
transcribed against an in-process AS. No TypeScript was run. A "Not testable" result is FAILURE in the harness
(untestableCheck, #248); it is kept apart here as "NOT_TESTABLE". In-process, 'unreachable' is an exception."""
import base64, hashlib, json, secrets
from urllib.parse import urlencode, urlsplit, urljoin, parse_qsl, quote, urlunsplit

b64u = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
DEFAULT_PORT = {"http": 80, "https": 443}


def origin(u):
    return (u.scheme, u.hostname, u.port or DEFAULT_PORT.get(u.scheme))


def probe(a, endpoint, params, redirect_uri):
    try:
        u = urlsplit(endpoint)
        q = dict(parse_qsl(u.query, keep_blank_values=True)); q.update(params)
        st, h, body = a.handle("GET", u.path + "?" + urlencode(q), {})
    except Exception as e:
        return {"kind": "unreachable", "message": repr(e)}
    h = {k.lower(): v for k, v in h.items()}
    if 300 <= st < 400:
        raw = h.get("location")
        if not raw:
            return {"kind": "elsewhere", "location": "(no Location header)"}
        loc, tgt = urlsplit(urljoin(endpoint, raw)), urlsplit(redirect_uri)
        if origin(loc) != origin(tgt) or (loc.path or "/") != (tgt.path or "/"):
            return {"kind": "elsewhere", "location": urlunsplit(loc)}
        pairs = parse_qsl(loc.query, keep_blank_values=True)
        get = lambda k: next((v for x, v in pairs if x == k), None)
        if get("code") is not None:
            return {"kind": "code", "code": get("code")}
        if get("error") is not None:
            return {"kind": "error-redirect", "error": get("error"), "state": [v for k, v in pairs if k == "state"]}
        return {"kind": "redirect"}
    if 400 <= st < 500:
        err = None
        try:
            j = json.loads(body)
            if isinstance(j, dict) and isinstance(j.get("error"), str):
                err = j["error"]
        except ValueError:
            pass
        return {"kind": "refused", "status": st, "error": err}
    if st >= 500:
        return {"kind": "server-error", "status": st}
    return {"kind": "page", "status": st}


def select_auth(md, secret):
    methods = md.get("token_endpoint_auth_methods_supported", ["client_secret_basic"])
    if not secret or "none" in methods:
        return "none"
    return next((m for m in ("client_secret_post", "client_secret_basic") if m in methods), None)


def redeem(a, md, cid, secret, resource, auth, redirect_uri, code):
    if not isinstance(md.get("token_endpoint"), str) or auth is None:
        return {"kind": "not-tried"}
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri,
            "code_verifier": b64u(secrets.token_bytes(32))}
    if resource:
        form["resource"] = resource
    headers = {"content-type": "application/x-www-form-urlencoded"}
    if auth == "client_secret_basic":
        headers["authorization"] = "Basic " + base64.b64encode(
            (quote(cid, safe="") + ":" + quote(secret, safe="")).encode()).decode()
    else:
        form["client_id"] = cid
        if auth == "client_secret_post":
            form["client_secret"] = secret
    try:
        st, _, body = a.handle("POST", urlsplit(md["token_endpoint"]).path, headers, urlencode(form).encode())
    except Exception as e:
        return {"kind": "unexpected", "message": repr(e)}
    try:
        j = json.loads(body)
    except ValueError:
        j = None
    j = j if isinstance(j, dict) else {}
    if any(isinstance(j.get(k), str) for k in ("access_token", "refresh_token", "id_token")):
        return {"kind": "issued"}
    if 400 <= st < 500:
        return {"kind": "refused", "status": st, "error": j.get("error") if isinstance(j.get("error"), str) else None}
    return {"kind": "unexpected", "message": "HTTP %s" % st}


def run(a, md, cid, secret=None, resource=None, port=4545):
    ep = md.get("authorization_endpoint") if md else None
    ids = ("pkce-downgrade", "error-redirect-state", "redirect-uri-exact")
    if not isinstance(ep, str) or not cid:
        return {}
    ruri = "http://127.0.0.1:%d/callback" % port

    def valid(uri, state):
        p = {"response_type": "code", "client_id": cid, "state": state, "redirect_uri": uri,
             "code_challenge": b64u(hashlib.sha256(b64u(secrets.token_bytes(32)).encode()).digest()),
             "code_challenge_method": "S256"}
        if resource:
            p["resource"] = resource
        return p
    new_state = lambda: b64u(secrets.token_bytes(16))
    control = probe(a, ep, valid(ruri, new_state()), ruri)
    if control["kind"] in ("refused", "error-redirect", "redirect", "server-error", "unreachable"):
        return {i: ("NOT_TESTABLE", "control: %s" % control["kind"]) for i in ids}

    s1 = new_state(); p = valid(ruri, s1); del p["code_challenge"], p["code_challenge_method"]
    down = probe(a, ep, p, ruri)
    red = redeem(a, md, cid, secret, resource, select_auth(md, secret), ruri, down["code"]) if down["kind"] == "code" else None
    s2 = new_state(); p = valid(ruri, s2); p["response_type"] = "conformance-unsupported"
    unsup = probe(a, ep, p, ruri)
    near = []
    for uri in (ruri + "/extra", ruri + "x"):
        p = valid(uri, new_state()); p["response_type"] = "conformance-unsupported"
        near.append((uri, probe(a, ep, p, uri)))
    return dict(zip(ids, (downgrade(down, red), error_state([(s1, down, "no code_challenge"), (s2, unsup, "unsupported response_type")]),
                          exact(unsup, near))))


def downgrade(p, red):
    k = p["kind"]
    if k == "code" and red:
        if red["kind"] == "issued":
            return "FAILURE", "code redeemed with a code_verifier"
        if red["kind"] == "refused" and red["status"] == 400 and red["error"] in ("invalid_grant", "invalid_request"):
            return "SUCCESS", "code issued; verifier refused with %s" % red["error"]
        return "NOT_TESTABLE", "code issued; redemption: %s" % json.dumps(red)
    if k == "error-redirect":
        return ("SUCCESS", "") if p["error"] == "invalid_request" else ("FAILURE", "error=%s" % p["error"])
    if k == "refused":
        if p["status"] != 400 or p["error"] is None:
            return "NOT_TESTABLE", "HTTP %s, error %s" % (p["status"], p["error"])
        return "FAILURE", "answered directly with 400 %s" % p["error"]
    if k in ("code", "redirect"):
        return "FAILURE", k
    return "NOT_TESTABLE", k


def error_state(rows):
    seen = [(s, p, l) for s, p, l in rows if p["kind"] == "error-redirect"]
    wrong = ["%s: state %s" % (l, "missing" if not p["state"] else "x%d, %s" % (len(p["state"]), "equal" if set(p["state"]) == {s} else "different"))
             for s, p, l in seen if p["state"] != [s]]
    if wrong:
        return "FAILURE", "; ".join(wrong)
    if not seen:
        return "NOT_TESTABLE", "no error redirect"
    return "SUCCESS", "seen: " + ", ".join(l for _, _, l in seen)


def exact(base, near):
    acc = [u for u, p in near if p["kind"] in ("code", "error-redirect", "redirect")]
    if acc:
        return "FAILURE", "redirected to " + ", ".join(acc)
    if any(p["kind"] in ("server-error", "unreachable") for _, p in near):
        return "NOT_TESTABLE", "unexpected answer to a near-match"
    if base["kind"] != "error-redirect":
        return "NOT_TESTABLE", "baseline: " + base["kind"]
    if all(p["kind"] == "refused" and p["status"] == 400 for _, p in near):
        return "SUCCESS", ""
    return "NOT_TESTABLE", "not every near-match got a 400"

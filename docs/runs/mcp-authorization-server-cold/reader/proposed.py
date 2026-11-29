#!/usr/bin/env python3
"""Proposed authorization-server checks for the gaps, each run against the frozen AS (must pass) and against the AS
with the named rule removed (must fail). usage: proposed.py AS.py out.json"""
import base64, hashlib, json, secrets, sys, types, os
from urllib.parse import parse_qs, urlencode, urlsplit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scenarios as S
SRC = open(sys.argv[1]).read()
msrc = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mutants.py")).read()
M = {n: (a, b) for n, a, b in eval(msrc[msrc.index("M = [") + 4: msrc.index("\nrows = []")])}
def mod(src): m = types.ModuleType("a"); exec(compile(src, "as", "exec"), m.__dict__); S.configure(m); return m
PORT = 4545; RED = "%s:%d%s" % (S.REDIRECT_URI_ORIGIN, PORT, S.REDIRECT_URI_PATH); FORM = {"content-type": "application/x-www-form-urlencoded"}
def pkce():
    v = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    return v, base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
def authorize(a, cid="public-client", redirect=RED, challenge=True, extra=None):
    v, c = pkce(); st = "s" + secrets.token_hex(8)
    p = {"response_type": "code", "client_id": cid, "state": st, "redirect_uri": redirect}
    if challenge: p.update({"code_challenge": c, "code_challenge_method": "S256"})
    p.update(extra or {})
    s, h, _ = a.handle("GET", "/authorize?" + urlencode(p), {})
    loc = {k.lower(): v for k, v in h.items()}.get("location")
    return s, loc, v
def code_of(loc): return parse_qs(urlsplit(loc).query).get("code", [None])[0]
def token(a, form, headers=FORM):
    s, h, b = a.handle("POST", "/token", headers, urlencode(form).encode())
    try: j = json.loads(b)
    except Exception: j = {}
    return s, j
def p_code_reuse(a):
    s, loc, v = authorize(a); code = code_of(loc)
    f = {"grant_type": "authorization_code", "code": code, "redirect_uri": RED, "code_verifier": v, "client_id": "public-client"}
    s1, _ = token(a, f); s2, j2 = token(a, f)
    return s1 == 200 and s2 == 400 and j2.get("error") == "invalid_grant"
def p_pkce_mismatch(a):
    s, loc, v = authorize(a); code = code_of(loc)
    other, _ = pkce()
    s2, j2 = token(a, {"grant_type": "authorization_code", "code": code, "redirect_uri": RED, "code_verifier": other, "client_id": "public-client"})
    return s2 == 400 and j2.get("error") == "invalid_grant"
def p_unregistered_redirect(a):
    evil = "http://127.0.0.1:%d/evil" % PORT
    s, loc, _ = authorize(a, redirect=evil)
    return not (loc or "").startswith(evil)
def p_missing_code_challenge(a):
    s, loc, _ = authorize(a, challenge=False)
    q = parse_qs(urlsplit(loc or "").query)
    return "code" not in q and (loc is None or q.get("error") == ["invalid_request"])
def p_oidc_discovery_pkce(a):
    s, h, b = a.handle("GET", "/.well-known/openid-configuration", {})
    if s != 200: return True
    m = json.loads(b); return isinstance(m.get("code_challenge_methods_supported"), list) and "S256" in m["code_challenge_methods_supported"]
def p_wrong_client_secret(a):
    s, j = token(a, {"grant_type": "authorization_code", "code": "not-a-code", "redirect_uri": RED, "code_verifier": "x" * 43,
                     "client_id": "confidential-client", "client_secret": "wrong"})
    return s in (400, 401) and j.get("error") == "invalid_client"
P = [
 ("code reused after a successful exchange is invalid_grant", p_code_reuse, "authorization code reusable",
  "OAuth 2.1 4.1.3: the AS MUST return an access token only once for a given code. Repeats the scenario's own token request; no second browser step."),
 ("code_verifier that does not match the challenge is invalid_grant", p_pkce_mismatch, "PKCE code_verifier not checked against the challenge",
  "OAuth 2.1 4.1.3: verify code_verifier against code_challenge. Needs a second authorization (one more browser step)."),
 ("unregistered redirect_uri is not redirected to", p_unregistered_redirect, "redirect_uri not checked at the authorization endpoint",
  "OAuth 2.1 2.3.1 and 4.1.2.1, MCP Open Redirection: exact match; MUST NOT redirect to an invalid redirect URI. One GET, before any login."),
 ("authorization request without code_challenge gets no code", p_missing_code_challenge, "code_challenge not required at the authorization endpoint",
  "OAuth 2.1 4.1.2.1: an AS MUST reject requests without code_challenge from public clients."),
 ("OpenID discovery document, if served, advertises S256", p_oidc_discovery_pkce, "OpenID discovery document without code_challenge_methods_supported",
  "MCP 2025-11-25: AS providing OpenID Connect Discovery MUST include code_challenge_methods_supported. The scenario reads only the first well-known URL that answers."),
 ("wrong client_secret is invalid_client", p_wrong_client_secret, "wrong client_secret accepted",
  "OAuth 2.1 3.2.1 and 3.2.4: authenticate the client when authentication is included; failure is invalid_client. No browser step (client authentication precedes the grant)."),
]
rows = []
for name, fn, mut, why in P:
    frozen = fn(mod(SRC)); mutant = fn(mod(SRC.replace(*M[mut], 1)))
    rows.append({"proposal": name, "rule_removed": mut, "why": why, "frozen_passes": frozen, "mutant_fails": not mutant, "isolates": frozen and not mutant})
json.dump(rows, open(sys.argv[2], "w"), indent=1)
for r in rows: print("OK " if r["isolates"] else "BAD", r["proposal"])
print(sum(r["isolates"] for r in rows), "of", len(rows), "isolate")

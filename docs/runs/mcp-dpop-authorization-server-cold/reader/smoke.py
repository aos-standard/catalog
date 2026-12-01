#!/usr/bin/env python3
import importlib.util, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from client import *
s = importlib.util.spec_from_file_location("a", sys.argv[1]); a = importlib.util.module_from_spec(s); s.loader.exec_module(a)
T = a.ISSUER + "/token"; n = bad = 0
def ok(name, cond, got=None):
    global n, bad
    n += 1
    if not cond:
        bad += 1; print("FAIL", name, got)
K = Key()
for alg in ("ES256", "RS256", "PS256"):
    k = Key(alg); st, h, b = redeem(a, proof(k, T))
    ok("accept " + alg, st == 200 and b["token_type"] == "DPoP" and claims_of(b["access_token"])["cnf"]["jkt"] == k.jkt, b)
st, h, b = redeem(a); ok("bearer", st == 200 and b["token_type"] == "Bearer" and "cnf" not in claims_of(b["access_token"]), b)
for u in ("https://AS.example:443/token", T + "?x=1#f", "https://as.example/a/../token", "https://as.example/%74oken"):
    st, h, b = redeem(a, proof(K, u)); ok("htu " + u, st == 200, b)
R = {"typ": dict(header={"typ": "JWT"}), "alg none": dict(header={"alg": "none"}), "alg HS256": dict(header={"alg": "HS256"}),
     "private jwk": dict(header={"jwk": dict(K.jwk, **K.d)}), "no jwk": dict(drop=("jwk",)), "crit": dict(header={"crit": ["x"], "x": 1}),
     "sig": dict(bad_sig=True), "other key": dict(sign_with=Key()), "htm": dict(claims={"htm": "GET"}), "htm case": dict(claims={"htm": "post"}),
     "htu": dict(claims={"htu": "https://as.example/authorize"}), "htu host": dict(claims={"htu": "https://evil.example/token"}),
     "iat old": dict(claims={"iat": int(time.time()) - 400}), "iat future": dict(claims={"iat": int(time.time()) + 400}),
     "iat string": dict(claims={"iat": str(int(time.time()))}), "jti empty": dict(claims={"jti": ""})}
for c in ("jti", "htm", "htu", "iat"):
    R["no " + c] = dict(drop=(c,))
for name, kw in R.items():
    st, h, b = redeem(a, proof(K, T, **kw)); ok("reject " + name, st == 400 and b["error"] == "invalid_dpop_proof", b)
st, h, b = redeem(a, [proof(K, T), proof(K, T)]); ok("two headers", st == 400 and b["error"] == "invalid_dpop_proof", b)
st, h, b = redeem(a, "not-a-jwt"); ok("not a jwt", st == 400 and b["error"] == "invalid_dpop_proof", b)
p = proof(K, T); redeem(a, p); st, h, b = redeem(a, p); ok("jti replay", st == 400, b)
c = code_for(a); redeem(a, proof(K, T, bad_sig=True), code=c); st, h, b = redeem(a, proof(K, T), code=c); ok("bad proof spends no code", st == 200, b)
st, h, b = redeem(a, proof(K, T), extra={"dpop_jkt": K.jkt}); ok("dpop_jkt match", st == 200, b)
st, h, b = redeem(a, proof(Key(), T), extra={"dpop_jkt": K.jkt}); ok("dpop_jkt other key", st == 400, b)
st, h, b = redeem(a, extra={"dpop_jkt": K.jkt}); ok("dpop_jkt no proof", st == 400, b)
st, h, b = redeem(a, proof(K, T)); rt = {"grant_type": "refresh_token", "client_id": "public-client", "refresh_token": b["refresh_token"]}
ok("refresh same key", post(a, rt, proof(K, T))[0] == 200); ok("refresh other key", post(a, rt, proof(Key(), T))[0] == 400); ok("refresh no proof", post(a, rt)[0] == 400)
a.CLIENTS["bound"] = {"secret": None, "redirect_uris": ["http://localhost:3000/callback"], "dpop_bound_access_tokens": True}
ok("bound client no proof", redeem(a, client="bound")[0] == 400); ok("bound client proof", redeem(a, proof(K, T), client="bound")[0] == 200)
st, h, b = redeem(a, proof(K, T, claims={"nonce": "made-up"})); ok("unknown nonce", st == 400 and b["error"] == "use_dpop_nonce" and "DPoP-Nonce" in h, b)
a.REQUIRE_NONCE = True
st, h, b = redeem(a, proof(K, T)); ok("nonce required", b["error"] == "use_dpop_nonce" and "DPoP-Nonce" in h, b)
st, h, b = redeem(a, proof(K, T, claims={"nonce": h["DPoP-Nonce"]})); ok("nonce accepted", st == 200, b)
print("%d/%d" % (n - bad, n))

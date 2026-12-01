#!/usr/bin/env python3
"""The authorization-server DPoP scenario of modelcontextprotocol/conformance at 96a6f94, and the probes PR #525 adds
at ff169cc, transcribed as checks against the in-process AS. Written after the AS was frozen. The browser step is the
AS's own redirect. Client: public, no secret (the confidential case is #601/#602)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from client import *
from urllib.parse import urlsplit, urlencode

REDIRECT = "http://127.0.0.1:4545/callback"
SUPPORTED = ["ES256", "RS256", "PS256"]      # the harness also has ES384/512, RS384/512, PS384/512, EdDSA; Key() does not


def strip_query(url):
    u = urlsplit(url)
    return "%s://%s%s" % (u.scheme, u.netloc, u.path)


def configure(a):
    for c in a.CLIENTS.values():
        c["redirect_uris"] = ["http://127.0.0.1/callback"]


class H:
    def __init__(self, a, client="public-client"):
        self.a, self.client = a, client

    def code(self):
        return code_for(self.a, self.client, REDIRECT, {"resource": "https://mcp.example.com"})

    def exchange(self, code, proof):
        c, v = code
        st, h, b = post(self.a, {"grant_type": "authorization_code", "code": c, "redirect_uri": REDIRECT, "code_verifier": v,
                                 "client_id": self.client, "resource": "https://mcp.example.com"}, proof)
        return st, {k.lower(): v for k, v in h.items()}, b


def issued(b):
    return isinstance(b.get("access_token"), str) and len(b["access_token"]) > 0


def run(a, pr525=False):
    configure(a)
    h = H(a)
    out = {}
    st, hd, body = a.handle("GET", "/.well-known/oauth-authorization-server", {})
    md = json.loads(body)
    if "dpop_signing_alg_values_supported" not in md:
        return {k: "SKIPPED" for k in ("metadata-alg-values", "no-none-alg", "token-binding")}
    algs = md["dpop_signing_alg_values_supported"]
    out["metadata-alg-values"] = "SUCCESS" if isinstance(algs, list) and algs else "FAILURE"
    forb = [x for x in (algs if isinstance(algs, list) else []) if isinstance(x, str) and (x.lower() == "none" or x.upper().startswith("HS"))]
    out["no-none-alg"] = "FAILURE" if forb else "SUCCESS"
    if not isinstance(algs, list):
        alg = None
    else:
        alg = next((x for x in algs if x in SUPPORTED), None) if algs else "ES256"
    if alg is None:
        out["token-binding"] = "SKIPPED"
        return out
    key = Key(alg)
    htu = strip_query(md["token_endpoint"])
    code = h.code()
    st, hd, b = h.exchange(code, proof(key, htu))
    challenged = st == 400 and b.get("error") == "use_dpop_nonce"
    nonce = hd.get("dpop-nonce") if challenged else None
    if challenged and nonce:
        st, hd, b = h.exchange(code, proof(key, htu, claims={"nonce": nonce}))
    if st != 200:
        out["token-binding"] = "FAILURE" if b.get("error") == "invalid_dpop_proof" else "SKIPPED"
    elif not issued(b):
        out["token-binding"] = "FAILURE"
    else:
        isd = isinstance(b.get("token_type"), str) and b["token_type"].lower() == "dpop"
        try:
            c = claims_of(b["access_token"]); jwt = True
            j = c.get("cnf", {}).get("jkt")
        except Exception:
            jwt, j = False, None
        out["token-binding"] = "SKIPPED" if isd and not jwt else "SUCCESS" if isd and j == key.jkt else "FAILURE"
    if not pr525:
        return out
    if challenged:
        out["525:nonce-header"] = "SUCCESS" if nonce else "FAILURE"
        if nonce:
            out["525:nonce-retry"] = "SUCCESS" if st == 200 and issued(b) else "FAILURE"
    if out["token-binding"] != "SUCCESS":
        out["525:invalid-proof"] = "FAILURE (not testable)"
        return out
    for name, p in (("tampered-signature", lambda: proof(key, htu, bad_sig=True)),
                    ("wrong-htu", lambda: proof(key, "https://dpop-negative.invalid/not-the-token-endpoint"))):
        st, hd, b = h.exchange(h.code(), p())           # no nonce, as in runInvalidProofProbes at ff169cc
        out["525:" + name] = ("FAILURE" if st == 200 and issued(b) else "SUCCESS" if st == 400 and b.get("error") == "invalid_dpop_proof"
                              else "WARNING" if st == 400 else "SKIPPED")
    if nonce:
        st, hd, b = h.exchange(h.code(), proof(key, htu, claims={"nonce": nonce + "-wrong"}))
        out["525:wrong-nonce"] = "FAILURE" if issued(b) else "SUCCESS" if 400 <= st < 500 else "SKIPPED"
    return out


def load(src_or_path, name="as_under_test"):
    import types
    src = open(src_or_path).read() if os.path.exists(src_or_path) else src_or_path
    m = types.ModuleType(name)
    exec(compile(src, name, "exec"), m.__dict__)
    return m


if __name__ == "__main__":
    res = {}
    for nonce in (False, True):
        for pr in (False, True):
            a = load(sys.argv[1]); a.REQUIRE_NONCE = nonce
            res["%s%s" % ("main+525" if pr else "main", " nonce-required" if nonce else "")] = run(a, pr)
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    for k, v in res.items():
        print(k, json.dumps(v))

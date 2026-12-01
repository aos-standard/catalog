#!/usr/bin/env python3
"""One rule of the frozen AS changed at a time; rerun the transcribed checks in four set-ups (main or main + PR #525,
nonce off or required). 'caught' = a check is FAILURE. 'warning' = no FAILURE, but a check that was SUCCESS is WARNING.
A mutant that only changes a check to SKIPPED is listed as 'skipped'. Otherwise it passes."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scenarios import load, run

M = [
 # name, rule, old, new
 ("signature not verified", "4.3 (6)", '    _verify(key, head["alg"], sig,', '    if False: _verify(key, head["alg"], sig,'),
 ("typ not checked", "4.3 (4)", '    if head.get("typ") != "dpop+jwt":', '    if False:'),
 ("private key in jwk accepted", "4.3 (7)", '    if any(k in jwk for k in ("d", "p", "q", "dp", "dq", "qi", "oth", "k")):', '    if False:'),
 ("htm not checked", "4.3 (8)", '    if claims.get("htm") != method:', '    if False:'),
 ("htu not checked", "4.3 (9)", '    if norm_htu(claims.get("htu")) != htu:', '    if False:'),
 ("htu: only the path compared", "4.3 (9)", '    if norm_htu(claims.get("htu")) != htu:', '    if urlsplit(norm_htu(claims.get("htu"))).path != urlsplit(htu).path:'),
 ("htu: only the host compared", "4.3 (9)", '    if norm_htu(claims.get("htu")) != htu:', '    if urlsplit(norm_htu(claims.get("htu"))).netloc != urlsplit(htu).netloc:'),
 ("iat missing accepted", "4.3 (3)", '    iat = claims.get("iat")\n', '    iat = claims.get("iat", time.time())\n'),
 ("old iat accepted", "4.3 (11)", '    if not abs(now - iat) <= DPOP_WINDOW:', '    if iat - now > DPOP_WINDOW:'),
 ("future iat accepted", "4.3 (11)", '    if not abs(now - iat) <= DPOP_WINDOW:', '    if now - iat > DPOP_WINDOW:'),
 ("jti missing accepted", "4.3 (3)", '    if not isinstance(claims.get("jti"), str) or not claims["jti"]:\n        raise ProofError("jti missing")', '    claims.setdefault("jti", secrets.token_urlsafe(16))'),
 ("more than one DPoP header accepted", "4.3 (1)", '    if len(values) != 1:', '    if False:'),
 ("a bad proof falls back to a Bearer token", "5", '            return _json(400, {"error": e.code, "error_description": str(e)}, extra)', '            bound = None\n            if e.code == "use_dpop_nonce": return _json(400, {"error": e.code}, extra)'),
 ("wrong error code for a bad proof", "5", '            return _json(400, {"error": e.code, "error_description": str(e)}, extra)', '            return _json(400, {"error": e.code if e.code == "use_dpop_nonce" else "invalid_request"}, extra)'),
 ("token_type Bearer for a bound token", "5", '"token_type": "DPoP" if bound else "Bearer"', '"token_type": "Bearer"'),
 ("cnf.jkt missing", "6.1", '    if bound:\n        c["cnf"] = {"jkt": bound}', '    if False:\n        c["cnf"] = {"jkt": bound}'),
 ("cnf.jkt over the whole jwk", "6.1", '    return jkt(head["jwk"])', '    return b64u(hashlib.sha256(json.dumps(head["jwk"]).encode()).digest())'),
 ("metadata field missing", "5.1", '            "dpop_signing_alg_values_supported": list(DPOP_ALGS),', ''),
 ("metadata lists none", "ext., 11.6", '"dpop_signing_alg_values_supported": list(DPOP_ALGS),', '"dpop_signing_alg_values_supported": list(DPOP_ALGS) + ["none"],'),
 ("dpop_jkt not enforced", "10", '    if rec["dpop_jkt"] is not None and rec["dpop_jkt"] != bound:', '    if False:'),
 ("refresh token not bound to the key", "5", '    if rec["jkt"] is not None and rec["jkt"] != bound:', '    if False:'),
 ("dpop_bound_access_tokens not enforced", "5.2", '    elif CLIENTS[cid].get("dpop_bound_access_tokens"):', '    elif False:'),
 ("unknown nonce accepted", "8, 4.3 (10)", '    if nonce is not None and not (isinstance(nonce, str) and', '    if False and not (isinstance(nonce, str) and'),
 ("use_dpop_nonce without a DPoP-Nonce header", "8", '            extra = {"DPoP-Nonce": new_nonce()} if e.code == "use_dpop_nonce" else None', '            extra = None'),
 ("required nonce not enforced", "8 (set-up)", '    if nonce is None and REQUIRE_NONCE:', '    if False:'),
]


def state(base, got):
    if any(v.startswith("FAILURE") for v in got.values()):
        return "caught"
    if any(v == "WARNING" and base.get(k) == "SUCCESS" for k, v in got.items()):
        return "warning"
    if any(v == "SKIPPED" and base.get(k) == "SUCCESS" for k, v in got.items()):
        return "skipped"
    return "passes"


if __name__ == "__main__":
    src = open(sys.argv[1]).read()
    setups = [("main", 0, 0), ("main, nonce", 0, 1), ("+525", 1, 0), ("+525, nonce", 1, 1)]
    base = {}
    for n, pr, nn in setups:
        a = load(src); a.REQUIRE_NONCE = bool(nn); base[n] = run(a, bool(pr))
        assert set(base[n].values()) == {"SUCCESS"}, base[n]
    out = []
    for name, rule, old, new in M:
        assert src.count(old) == 1, (name, src.count(old))
        row = {"mutant": name, "rule": rule, "result": {}, "checks": {}}
        for n, pr, nn in setups:
            a = load(src.replace(old, new)); a.REQUIRE_NONCE = bool(nn)
            try:
                g = run(a, bool(pr))
                row["result"][n] = state(base[n], g)
            except Exception as e:
                g = {"crash": repr(e)}; row["result"][n] = "crash"
            row["checks"][n] = {k: v for k, v in g.items() if v != "SUCCESS"}
        out.append(row)
        print(name.ljust(46), rule.ljust(12), " | ".join("%s: %s" % (n, row["result"][n]) for n, _, _ in setups))
    json.dump(out, open(sys.argv[2], "w"), indent=1)
    for n, _, _ in setups:
        c = {}
        for r in out:
            c[r["result"][n]] = c.get(r["result"][n], 0) + 1
        print(n, len(out), c)

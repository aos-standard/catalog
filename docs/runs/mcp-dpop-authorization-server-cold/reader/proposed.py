#!/usr/bin/env python3
"""Proposed checks. Each must pass on the frozen AS and fail on the AS without the named rule, with the nonce off and
required. Probes carry the server's nonce when one is needed. Also: what PR #525's probes report for an AS that checks
the nonce before the rest of the proof (section 4.3: the checks may be performed in any order), without and with a nonce."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from client import *
from scenarios import load, run, configure, H, issued
from mutants import M

RULES = {m[0]: m for m in M}
MOVE_FROM = '''    nonce = claims.get("nonce")
    if nonce is None and REQUIRE_NONCE:
        raise ProofError("nonce required", "use_dpop_nonce")
'''
MOVE_TO = '    key = _public_key(head.get("jwk"), head["alg"])\n    _verify('


def nonce_first(src):
    """The frozen AS with the 'nonce required' check moved before the signature check. No rule is removed."""
    assert src.count(MOVE_FROM) == 1 and src.count(MOVE_TO) == 1
    src = src.replace(MOVE_FROM, '    nonce = claims.get("nonce")\n')
    return src.replace(MOVE_TO, '    if claims.get("nonce") is None and REQUIRE_NONCE:\n        raise ProofError("nonce required", "use_dpop_nonce")\n' + MOVE_TO)


def mutate(src, name):
    _, _, old, new = RULES[name]
    assert src.count(old) == 1, name
    return src.replace(old, new)


HTU = "https://as.example/token"
CASES = [
 ("wrong-typ", "4.3 (4), 11.5", "typ not checked", lambda k, c: proof(k, HTU, header={"typ": "JWT"}, claims=c)),
 ("private-key-in-jwk", "4.3 (7)", "private key in jwk accepted", lambda k, c: proof(k, HTU, header={"jwk": dict(k.jwk, **k.d)}, claims=c)),
 ("wrong-htm", "4.3 (8)", "htm not checked", lambda k, c: proof(k, HTU, htm="GET", claims=c)),
 ("htu-same-host-other-path", "4.3 (9)", "htu: only the host compared", lambda k, c: proof(k, "https://as.example/authorize", claims=c)),
 ("htu-other-host-same-path", "4.3 (9)", "htu: only the path compared", lambda k, c: proof(k, "https://dpop-negative.invalid/token", claims=c)),
 ("missing-jti", "4.3 (3)", "jti missing accepted", lambda k, c: proof(k, HTU, drop=("jti",), claims=c)),
 ("missing-iat", "4.3 (3)", "iat missing accepted", lambda k, c: proof(k, HTU, drop=("iat",), claims=c)),
 ("iat-one-day-old (no nonce in use)", "4.3 (11), 11.1", "old iat accepted", lambda k, c: proof(k, HTU, claims=dict(c, iat=int(time.time()) - 86400))),
 ("iat-one-day-ahead (no nonce in use)", "4.3 (11), 11.1", "future iat accepted", lambda k, c: proof(k, HTU, claims=dict(c, iat=int(time.time()) + 86400))),
 ("two-dpop-headers", "4.3 (1)", "more than one DPoP header accepted", lambda k, c: [proof(k, HTU, claims=c), proof(k, HTU, claims=c)]),
]
PR525 = [("tampered-signature", lambda k, c: proof(k, HTU, bad_sig=True, claims=c)),
         ("wrong-htu", lambda k, c: proof(k, "https://dpop-negative.invalid/not-the-token-endpoint", claims=c))]


def probe(src, build, required, carry=True):
    a = load(src); a.REQUIRE_NONCE = required; configure(a)
    h, k, c = H(a), Key(), {}
    if required and carry:
        st, hd, b = h.exchange(h.code(), proof(k, HTU))
        c = {"nonce": hd["dpop-nonce"]}
    st, hd, b = h.exchange(h.code(), build(k, c))
    return ("FAILURE" if issued(b) else "SUCCESS" if st == 400 and b.get("error") == "invalid_dpop_proof"
            else "WARNING" if st == 400 else "SKIPPED")


if __name__ == "__main__":
    src = open(sys.argv[1]).read()
    out, ok = {"proposed": [], "pr525_nonce": []}, 0
    for name, rule, mut, build in CASES:
        modes = [False] if "no nonce" in name else [False, True]
        r = {"case": name, "rule": rule, "without": mut}
        r["frozen"] = [probe(src, build, n) for n in modes]
        r["mutant"] = [probe(mutate(src, mut), build, n) for n in modes]
        r["isolates"] = set(r["frozen"]) == {"SUCCESS"} and set(r["mutant"]) == {"FAILURE"}
        ok += r["isolates"]
        out["proposed"].append(r)
        print(name.ljust(38), "frozen", r["frozen"], "mutant", r["mutant"], "ISOLATES" if r["isolates"] else "NO")
    print("%d/%d isolate" % (ok, len(CASES)))
    nf = nonce_first(src)
    a = load(nf); a.REQUIRE_NONCE = True
    print("nonce-first AS, full main+525 run:", {k: v for k, v in run(a, True).items() if v != "SUCCESS"})
    servers = [("frozen AS (conforming)", src), ("nonce-first AS (conforming)", nf),
               ("AS without signature check", mutate(src, "signature not verified")),
               ("AS without htu check", mutate(src, "htu not checked"))]
    for sname, s in servers:
        for pname, build in PR525:
            r = {"server": sname, "probe": pname, "no nonce (as at ff169cc)": probe(s, build, True, False), "with the server's nonce": probe(s, build, True, True)}
            out["pr525_nonce"].append(r)
            print(sname.ljust(30), pname.ljust(20), "| no nonce:", r["no nonce (as at ff169cc)"].ljust(8), "| with nonce:", r["with the server's nonce"])
    json.dump(out, open(sys.argv[2], "w"), indent=1)

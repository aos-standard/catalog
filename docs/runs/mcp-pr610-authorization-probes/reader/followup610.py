#!/usr/bin/env python3
"""Added AFTER the pull request's code was read and the first run (run610.json) was seen. usage: followup610.py AS.py out.json
Four servers x three ways of running the client. 'no_challenge_no_verifier' redeems the code as a plain OAuth 2.0
client would: no code_challenge, no code_verifier."""
import json, os, sys, types
from urllib.parse import urlencode, urlsplit, parse_qsl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scenarios as S, probes610 as P
from extra_removals import EXTRA, DOWNGRADE, apply
SRC = open(sys.argv[1]).read()
def edit(src, pairs):
    for x, y in pairs:
        assert src.count(x) == 1, x
        src = src.replace(x, y, 1)
    return src
# RFC 9700 style: PKCE optional. Without a challenge, a token request with a verifier is refused and one without is accepted.
OPTIONAL = edit(SRC, DOWNGRADE[:2] + [('    if cv is None:\n        return _json(400, {"error": "invalid_request", "error_description": "code_verifier missing"})\n    if not (43',
    '    if rec["nochallenge"] and cv is not None:\n        return _json(400, {"error": "invalid_grant"})\n    if cv is None and not rec["nochallenge"]:\n        return _json(400, {"error": "invalid_request", "error_description": "code_verifier missing"})\n    if not rec["nochallenge"] and not (43'),
    (DOWNGRADE[2][0], DOWNGRADE[2][1])])
PUBLIC_REJECTED = edit(OPTIONAL, [('    if cc is None:\n        cc, ccm', '    if cc is None and client["secret"] is None:\n        return err("invalid_request", "code_challenge required")\n    if cc is None:\n        cc, ccm')])
SERVERS = {"frozen AS": SRC, "PKCE optional for every client (verifier refused when there was no challenge)": OPTIONAL,
           "PKCE optional for confidential clients only": PUBLIC_REJECTED,
           "no challenge: any verifier accepted": apply(SRC, next(e for e in EXTRA if e[2] is None))}
def mod(src):
    m = types.ModuleType("a"); exec(compile(src, "as", "exec"), m.__dict__); S.configure(m); return m
out = {}
for name, src in SERVERS.items():
    out[name] = {}
    for label, cid, sec, drop in (("public", "public-client", None, False), ("confidential, 'none' advertised (#601)", "confidential-client", "s3cret", False),
                                  ("confidential, 'none' not advertised", "confidential-client", "s3cret", True)):
        a = mod(src); md = a.metadata()
        if drop: md["token_endpoint_auth_methods_supported"] = ["client_secret_basic", "client_secret_post"]
        res = list(P.run(a, md, cid, sec, None)["pkce-downgrade"])
        r = "http://127.0.0.1:4545/callback"
        st, h, _ = a.handle("GET", "/authorize?" + urlencode({"response_type": "code", "client_id": cid, "state": "s", "redirect_uri": r}), {})
        code = dict(parse_qsl(urlsplit(h.get("Location", "")).query)).get("code")
        plain = "no code"
        if code:
            f = {"grant_type": "authorization_code", "client_id": cid, "code": code, "redirect_uri": r}
            if sec: f["client_secret"] = sec
            st, _, b = a.handle("POST", "/token", {"content-type": "application/x-www-form-urlencoded"}, urlencode(f).encode())
            plain = "token issued" if "access_token" in json.loads(b) else "refused %s %s" % (st, json.loads(b).get("error"))
        out[name][label] = {"pkce-downgrade": res, "no_challenge_no_verifier": plain}
json.dump(out, open(sys.argv[2], "w"), indent=1)
for n, d in out.items():
    print(n)
    for l, v in d.items(): print("   ", l.ljust(42), v)

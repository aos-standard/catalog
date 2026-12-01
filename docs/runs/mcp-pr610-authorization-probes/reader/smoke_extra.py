import sys, os, types, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scenarios as S
from extra_removals import EXTRA, apply
from urllib.parse import urlencode, urlsplit, parse_qsl
SRC = open(sys.argv[1]).read()
def mod(src):
    m = types.ModuleType("a"); exec(compile(src, "as", "exec"), m.__dict__); S.configure(m); return m
def req(a, **kw):
    p = {"response_type": "code", "client_id": "public-client", "state": "STATE0123456789", "redirect_uri": "http://127.0.0.1:4545/callback", "code_challenge": "E" * 43, "code_challenge_method": "S256"}
    p.update(kw); p = {k: v for k, v in p.items() if v is not None}
    st, h, b = a.handle("GET", "/authorize?" + urlencode(p), {})
    return st, parse_qsl(urlsplit(h.get("Location", "")).query)
def show(a):
    r1 = req(a, code_challenge=None, code_challenge_method=None); r2 = req(a, response_type="nope")
    out = {"no_challenge": [r1[0], sorted(k + ("=" + v if k in ("state", "error") else "") for k, v in r1[1])],
           "bad_response_type": [r2[0], sorted(k + ("=" + v if k in ("state", "error") else "") for k, v in r2[1])]}
    for s in ("/extra", "x", "?a=b"):
        out["uri+" + s] = req(a, redirect_uri="http://127.0.0.1:4545/callback" + s)[0]
    code = dict(r1[1]).get("code")
    if code:
        st, h, b = a.handle("POST", "/token", {"content-type": "application/x-www-form-urlencoded"}, urlencode({"grant_type": "authorization_code", "client_id": "public-client", "code": code, "redirect_uri": "http://127.0.0.1:4545/callback", "code_verifier": "v" * 43}).encode())
        out["redeem_with_verifier"] = [st, "access_token" in json.loads(b)]
    return out
base = show(mod(SRC)); print("BASE", json.dumps(base))
for e in EXTRA:
    g = show(mod(apply(SRC, e)))
    d = {k: g.get(k) for k in g if g.get(k) != base.get(k)}
    print("DIFF" if d else "NO-DIFF", e[0], json.dumps(d))

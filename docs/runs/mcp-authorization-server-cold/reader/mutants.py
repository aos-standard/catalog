#!/usr/bin/env python3
"""One rule of the frozen AS changed at a time; rerun the transcribed scenarios. A mutant is caught when any check's
status differs from the frozen AS's. usage: mutants.py AS.py out.json"""
import json, sys, types, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scenarios as S
SRC = open(sys.argv[1]).read()
def mod(src): m = types.ModuleType("a"); exec(compile(src, "as", "exec"), m.__dict__); return m
def statuses(src): return {k: v[0] for k, v in S.run_all(mod(src)).items()}
base = statuses(SRC)
M = [
 ("PKCE code_verifier not checked against the challenge", "    if b64u(hashlib.sha256(cv.encode(\"ascii\")).digest()) != rec[\"challenge\"]:", "    if False:"),
 ("code_verifier not required", "    if cv is None:\n        return _json(400, {\"error\": \"invalid_request\", \"error_description\": \"code_verifier missing\"})\n    if not", "    if cv is None:\n        cv = 'x' * 43\n    if False and not"),
 ("code_challenge not required at the authorization endpoint", "    if cc is None:\n        return err(\"invalid_request\", \"code_challenge required\")", "    if cc is None:\n        cc, ccm = 'x' * 43, 'S256'"),
 ("plain code_challenge_method accepted", "    if ccm != \"S256\":", "    if ccm not in (\"S256\", \"plain\"):"),
 ("authorization code reusable", "    if rec[\"used\"]:", "    if False:"),
 ("authorization code not bound to the client", "    if rec[\"client_id\"] != cid:", "    if False:"),
 ("authorization code never expires", "    if rec is None or time.time() - rec[\"iat\"] > CODE_TTL:", "    if rec is None:"),
 ("redirect_uri not checked at the authorization endpoint", "    elif not _redirect_ok(client[\"redirect_uris\"], ruri):", "    elif False:"),
 ("redirect_uri matched by prefix", "    if given in registered:\n        return True", "    if any(given.startswith(r.split('/callback')[0]) for r in registered):\n        return True"),
 ("redirect_uri in the token request not compared", "    if \"redirect_uri\" in form and form[\"redirect_uri\"] != rec[\"redirect_uri\"]:", "    if False:"),
 ("unknown client_id redirects with an error instead of stopping", "        return 400, {\"Content-Type\": \"text/plain\"}, b\"invalid client_id\"       # no redirect", "        return _redirect(p.get('redirect_uri', 'http://attacker.example/cb'), {'error': 'invalid_request'})"),
 ("repeated parameters accepted", "    if dup:\n        return err(\"invalid_request\", \"parameter repeated: \" + \",\".join(sorted(dup)))", "    if False:\n        pass"),
 ("confidential client accepted without authentication", "    if c[\"secret\"] is not None:\n        return None, _json(400, {\"error\": \"invalid_client\", \"error_description\": \"confidential client must authenticate\"})", "    pass"),
 ("wrong client_secret accepted", "        if c[\"secret\"] is None or not secrets.compare_digest(c[\"secret\"], post):", "        if c[\"secret\"] is None:"),
 ("state not returned", "    q = {\"code\": code, \"iss\": ISSUER}\n    if state is not None:\n        q[\"state\"] = state", "    q = {\"code\": code, \"iss\": ISSUER}"),
 ("iss differs from the metadata issuer", "    q = {\"code\": code, \"iss\": ISSUER}", "    q = {\"code\": code, \"iss\": ISSUER + '/other'}"),
 ("Cache-Control: no-store missing", "    h = {\"Content-Type\": \"application/json\", \"Cache-Control\": \"no-store\"}", "    h = {\"Content-Type\": \"application/json\"}"),
 ("S256 missing from code_challenge_methods_supported", "            \"code_challenge_methods_supported\": [\"S256\"],", "            \"code_challenge_methods_supported\": [\"plain\"],"),
 ("OpenID discovery document without code_challenge_methods_supported", "        return _json(200, metadata())", "        return _json(200, metadata() if path.endswith('oauth-authorization-server') else {k: v for k, v in metadata().items() if k != 'code_challenge_methods_supported'})"),
 ("issuer with a trailing slash", "    return {\"issuer\": ISSUER,", "    return {\"issuer\": ISSUER + '/',"),
 ("token_type missing", "    out = {\"access_token\": at, \"token_type\": \"Bearer\", \"expires_in\": 3600}", "    out = {\"access_token\": at, \"expires_in\": 3600}"),
 ("token endpoint accepts a JSON body", "    if ct.split(\";\")[0].strip().lower() != \"application/x-www-form-urlencoded\":", "    if False:"),
]
rows = []
for name, a, b in M:
    assert SRC.count(a) == 1, name
    got = statuses(SRC.replace(a, b, 1))
    diff = {k: [base[k], got[k]] for k in base if got.get(k) != base[k]}
    rows.append({"mutant": name, "changed": diff, "caught": bool(diff)})
json.dump({"baseline": base, "mutants": rows}, open(sys.argv[2], "w"), indent=1)
for r in rows: print("CAUGHT " if r["caught"] else "SURVIVE", r["mutant"], r["changed"] if r["caught"] else "")
print(sum(r["caught"] for r in rows), "of", len(rows), "caught")

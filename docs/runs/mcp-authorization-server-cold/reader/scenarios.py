#!/usr/bin/env python3
"""The authorization-server scenarios of modelcontextprotocol/conformance at 96a6f94 (metadata endpoint, authorization
code grant), transcribed as checks against an in-process AS: handle(method, url, headers, body). The browser step is
replaced by following the AS's redirect (the AS under test auto-consents). Written after the AS was frozen.
Each check returns "SUCCESS" / "FAILURE" / "WARNING" / "SKIPPED" with a message, as the TypeScript does."""
import base64
import hashlib
import json
import secrets
from urllib.parse import parse_qs, urlencode, urlsplit

REDIRECT_URI_ORIGIN, REDIRECT_URI_PATH = "http://127.0.0.1", "/callback"


def path_of(url):
    u = urlsplit(url)
    return u.path + (("?" + u.query) if u.query else "")


def get(a, url):
    st, h, b = a.handle("GET", path_of(url), {})
    return st, {k.lower(): v for k, v in h.items()}, b


def metadata_scenario(a, server_url):
    base = urlsplit(server_url)
    origin = "%s://%s" % (base.scheme, base.netloc)
    path = base.path.rstrip("/")
    urls = []
    for u in (origin + "/.well-known/oauth-authorization-server" + path, origin + "/.well-known/openid-configuration" + path,
              origin + path + "/.well-known/openid-configuration"):
        if u not in urls:
            urls.append(u)
    resp = None
    for u in urls:
        st, h, b = get(a, u)
        if st == 200:
            resp = (h, b)
            break
    checks = []
    if resp is None:
        return [("authorization-server-metadata", "FAILURE", "All authorization server metadata endpoints returned invalid status code.")], None
    h, b = resp
    if "application/json" not in h.get("content-type", "").lower():
        return [("authorization-server-metadata", "FAILURE", "Invalid Content-Type")], None
    body = json.loads(b)
    errs = []
    for k in ("authorization_endpoint", "token_endpoint"):
        if not isinstance(body.get(k), str) or not body.get(k):
            errs.append("no valid " + k)
    if not isinstance(body.get("response_types_supported"), list) or "code" not in body["response_types_supported"]:
        errs.append("no valid response_types_supported")
    if not isinstance(body.get("code_challenge_methods_supported"), list) or "S256" not in body["code_challenge_methods_supported"]:
        errs.append("no valid code_challenge_methods_supported")
    if body.get("issuer") != server_url:
        errs.append("Invalid issuer: %r" % body.get("issuer"))
    checks.append(("authorization-server-metadata", "FAILURE" if errs else "SUCCESS", ", ".join(errs)))
    cimd = body.get("client_id_metadata_document_supported")
    checks.append(("authorization-server-metadata-cimd", "SUCCESS" if cimd is True else "WARNING", ""))
    return checks, body


def code_grant_scenario(a, metadata, client_id, client_secret=None, resource=None, port=4545):
    if not client_id:
        return [("authorization-code-grant", "SKIPPED", "requires --client-id")]
    state = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    if metadata is None:
        return [("authorization-code-grant", "FAILURE", "Invalid authorization server metadata")]
    methods = metadata.get("token_endpoint_auth_methods_supported", ["client_secret_basic"])
    if not client_secret or "none" in methods:
        auth = "none"
    elif "client_secret_post" in methods:
        auth = "client_secret_post"
    elif "client_secret_basic" in methods:
        auth = "client_secret_basic"
    else:
        return [("authorization-code-grant", "SKIPPED", "no supported auth method")]
    redirect = "%s:%d%s" % (REDIRECT_URI_ORIGIN, port, REDIRECT_URI_PATH)
    params = {"response_type": "code", "client_id": client_id, "state": state, "redirect_uri": redirect,
              "code_challenge": challenge, "code_challenge_method": "S256"}
    if resource:
        params["resource"] = resource
    st, h, _ = get(a, metadata["authorization_endpoint"] + "?" + urlencode(params))
    loc = h.get("location")
    if st not in (301, 302, 303, 307, 308) or not loc or not loc.startswith(redirect):
        return [("authorization-code-grant", "FAILURE", "no callback (status %s)" % st)]   # the harness would time out
    url = urlsplit(loc)
    q = parse_qs(url.query, keep_blank_values=True)
    errs = []
    if "error" in q:
        return [("authorization-code-grant", "FAILURE", "Authorization error: %s" % q["error"][0])]
    if "%s://%s" % (url.scheme, url.netloc) != "%s:%d" % (REDIRECT_URI_ORIGIN, port):
        errs.append("Invalid origin")
    if url.path != REDIRECT_URI_PATH:
        errs.append("Invalid path")
    if q.get("state") != [state]:
        return [("authorization-code-grant", "FAILURE", "Invalid state parameter")]
    code = q.get("code", [])
    if len(code) != 1 or code[0] == "":
        return [("authorization-code-grant", "FAILURE", "Invalid code parameter")]
    iss = q.get("iss", [])
    if iss and (len(iss) != 1 or iss[0] != metadata.get("issuer")):
        errs.append("Invalid iss parameter")
    form = {"grant_type": "authorization_code", "code": code[0], "redirect_uri": redirect, "code_verifier": verifier}
    if resource:
        form["resource"] = resource
    headers = {"content-type": "application/x-www-form-urlencoded"}
    if auth == "none":
        form["client_id"] = client_id
    elif auth == "client_secret_post":
        form["client_id"] = client_id
        form["client_secret"] = client_secret
    else:
        from urllib.parse import quote
        headers["authorization"] = "Basic " + base64.b64encode(("%s:%s" % (quote(client_id, safe=""), quote(client_secret, safe=""))).encode()).decode()
    st, th, tb = a.handle("POST", path_of(metadata["token_endpoint"]), headers, urlencode(form).encode())
    th = {k.lower(): v for k, v in th.items()}
    if st != 200:
        return [("authorization-code-grant", "FAILURE", "Invalid status code: %s" % st)]
    body = json.loads(tb)
    if "application/json" not in th.get("content-type", "").lower():
        errs.append("Invalid Content-Type")
    if "no-store" not in th.get("cache-control", "").lower():
        errs.append("Invalid Cache-Control")
    if not isinstance(body, dict):
        return [("authorization-code-grant", "FAILURE", "body not an object")]
    if not isinstance(body.get("access_token"), str):
        errs.append("Missing access_token")
    if not isinstance(body.get("token_type"), str):
        errs.append("Missing token_type")
    return [("authorization-code-grant", "FAILURE" if errs else "SUCCESS", ", ".join(errs))]


def configure(a, port=4545):
    """What an operator does before running the scenario: register the harness's loopback redirect URI."""
    for c in a.CLIENTS.values():
        c["redirect_uris"] = ["%s%s" % (REDIRECT_URI_ORIGIN, REDIRECT_URI_PATH)]   # loopback: any port


def run_all(a, server_url=None):
    configure(a)
    server_url = server_url or a.ISSUER
    out = {}
    m, body = metadata_scenario(a, server_url)
    for cid, st, msg in m:
        out[cid] = (st, msg)
    for label, cid, secret in (("public", "public-client", None), ("confidential", "confidential-client", "s3cret")):
        for k, st, msg in code_grant_scenario(a, body, cid, secret, resource="https://mcp.example.com"):
            out["%s[%s]" % (k, label)] = (st, msg)
    return out


if __name__ == "__main__":
    import sys, importlib.util
    s = importlib.util.spec_from_file_location("a", sys.argv[1]); a = importlib.util.module_from_spec(s); s.loader.exec_module(a)
    res = run_all(a)
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    for k, (st, msg) in res.items():
        print(st.ljust(8), k, msg)

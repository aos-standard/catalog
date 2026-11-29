"""Own smoke flow (no scenario read): metadata, authorize with PKCE, token, reuse."""
import sys, importlib.util, hashlib, base64, json
from urllib.parse import urlsplit, parse_qs, urlencode
s = importlib.util.spec_from_file_location("a", sys.argv[1]); a = importlib.util.module_from_spec(s); s.loader.exec_module(a)
v = "x" * 50; ch = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
print(a.handle("GET", "/.well-known/oauth-authorization-server", {})[0])
st, h, _ = a.handle("GET", "/authorize?" + urlencode({"response_type": "code", "client_id": "public-client", "redirect_uri": "http://localhost:4567/callback", "code_challenge": ch, "code_challenge_method": "S256", "state": "abc"}), {})
q = parse_qs(urlsplit(h["Location"]).query); print(st, sorted(q))
body = urlencode({"grant_type": "authorization_code", "code": q["code"][0], "code_verifier": v, "client_id": "public-client", "redirect_uri": "http://localhost:4567/callback"}).encode()
H = {"Content-Type": "application/x-www-form-urlencoded"}
print(a.handle("POST", "/token", H, body)[0], a.handle("POST", "/token", H, body)[2])

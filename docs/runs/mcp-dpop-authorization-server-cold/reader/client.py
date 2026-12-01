#!/usr/bin/env python3
"""Proof builder and flow helpers used by the smoke test, the transcription and the proposed checks."""
import base64, hashlib, json, secrets, time
from urllib.parse import parse_qs, urlencode, urlsplit
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


class Key:
    def __init__(self, alg="ES256"):
        self.alg = alg
        if alg == "ES256":
            self.k = ec.generate_private_key(ec.SECP256R1())
            n = self.k.public_key().public_numbers()
            self.jwk = {"kty": "EC", "crv": "P-256", "x": b64u(n.x.to_bytes(32, "big")), "y": b64u(n.y.to_bytes(32, "big"))}
            self.d = {"d": b64u(self.k.private_numbers().private_value.to_bytes(32, "big"))}
        else:
            self.k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            n = self.k.public_key().public_numbers()
            self.jwk = {"kty": "RSA", "n": b64u(n.n.to_bytes(256, "big")), "e": "AQAB"}
        req = {k: self.jwk[k] for k in sorted(self.jwk)}
        self.jkt = b64u(hashlib.sha256(json.dumps(req, separators=(",", ":")).encode()).digest())

    def sign(self, data):
        if self.alg == "ES256":
            r, s = decode_dss_signature(self.k.sign(data, ec.ECDSA(hashes.SHA256())))
            return r.to_bytes(32, "big") + s.to_bytes(32, "big")
        if self.alg == "RS256":
            return self.k.sign(data, padding.PKCS1v15(), hashes.SHA256())
        return self.k.sign(data, padding.PSS(padding.MGF1(hashes.SHA256()), 32), hashes.SHA256())


def proof(key, htu, htm="POST", header=None, claims=None, drop=(), bad_sig=False, sign_with=None):
    h = {"typ": "dpop+jwt", "alg": key.alg, "jwk": key.jwk}
    h.update(header or {})
    c = {"jti": secrets.token_urlsafe(16), "htm": htm, "htu": htu, "iat": int(time.time())}
    c.update(claims or {})
    for d in drop:
        h.pop(d, None)
        c.pop(d, None)
    data = b64u(json.dumps(h).encode()) + "." + b64u(json.dumps(c).encode())
    sig = bytearray((sign_with or key).sign(data.encode()))
    if bad_sig:
        sig[5] ^= 1
    return data + "." + b64u(bytes(sig))


def code_for(a, client="public-client", redirect="http://localhost:3000/callback", extra=None):
    v = secrets.token_urlsafe(48)
    q = {"response_type": "code", "client_id": client, "redirect_uri": redirect, "state": "s",
         "code_challenge": b64u(hashlib.sha256(v.encode()).digest()), "code_challenge_method": "S256"}
    q.update(extra or {})
    st, h, _ = a.handle("GET", "/authorize?" + urlencode(q), {})
    return parse_qs(urlsplit(h["Location"]).query)["code"][0], v


def post(a, form, dpop=None):
    hs = [("Content-Type", "application/x-www-form-urlencoded")]
    for p in ([dpop] if isinstance(dpop, str) else dpop or []):
        hs.append(("DPoP", p))
    st, h, b = a.handle("POST", "/token", hs, urlencode(form).encode())
    return st, h, json.loads(b)


def redeem(a, dpop=None, client="public-client", secret=None, code=None, extra=None):
    c, v = code or code_for(a, client, extra=extra)
    f = {"grant_type": "authorization_code", "code": c, "code_verifier": v, "client_id": client,
         "redirect_uri": "http://localhost:3000/callback"}
    if secret:
        f["client_secret"] = secret
    return post(a, f, dpop)


def claims_of(jwt):
    p = jwt.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))

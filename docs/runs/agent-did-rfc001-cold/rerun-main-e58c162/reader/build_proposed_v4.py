#!/usr/bin/env python3
"""Three proposed vectors for requests that carry more than one signature (RFC-001 6.5, anti-replay guide).
The 98 vectors at e58c162 have two such vectors (#325), both with one valid Agent-DID label. These cover:
  P1 two Agent-DID labels, the first one's signature invalid and the second valid  -> accepted (open question, see README)
  P2 two Agent-DID labels, both rejected for different reasons                     -> the first one's reason
  P3 a Web Bot Auth label first, then an Agent-DID label with an invalid signature -> the Agent-DID label's reason
Fixture keys, DID, clock, Date and body; the Web Bot Auth label is copied byte-for-byte from
accept-additional-ml-dsa-signature-first. Ed25519 makes every vector byte-reproducible.
usage: build_proposed_v4.py upstream/fixtures/http-verification-vectors.json out.json"""
import json, sys, base64, hashlib, re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

src, out = sys.argv[1:3]
F = json.load(open(src, encoding="utf-8"))
V = {v["id"]: v for v in F["vectors"]}
valid = V["valid"]
sk = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(F["keys"]["key-1"]["seedHex"]))
KID, DID, CLOCK = F["keys"]["key-1"]["id"], F["did"], F["clock"]
req = valid["request"]
body, url, method, date = req["body"], req["url"], req["method"], valid["headers"]["Date"]
m = re.fullmatch(r"https://([^/?#]+)([^?#]*)(\?[^#]*)?", url)
authority, path, query = m.group(1), m.group(2) or "/", m.group(3) or "?"
cd = "sha-256=:" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + ":"


def params(label, nonce, created, expires):
    comps = '("@method" "@authority" "@path" "@query" "content-digest" "date" "agent-did";key="%s")' % label
    return comps + ';created=%d;expires=%d;nonce="%s";keyid="%s";alg="ed25519";tag="agent-did"' % (created, expires, nonce, KID)


def base(label, p):
    return "\n".join(['"@method": ' + method, '"@authority": ' + authority, '"@path": ' + path, '"@query": ' + query,
                      '"content-digest": ' + cd, '"date": ' + date, '"agent-did";key="%s": "%s"' % (label, DID),
                      '"@signature-params": ' + p])


def sig(label, nonce, created, expires, good=True):
    """Returns (Signature-Input member, Signature member, signature base). A bad signature signs the base with the
    nonce changed, so it is a well-formed Ed25519 signature that does not verify over the declared parameters."""
    p = params(label, nonce, created, expires)
    b = base(label, p)
    signed = b if good else base(label, params(label, nonce + "x", created, expires))
    return label + "=" + p, label + "=:" + base64.b64encode(sk.sign(signed.encode())).decode() + ":", b


def headers(inputs, sigs, agent_labels, extra=None):
    h = {"Agent-DID": ", ".join('%s="%s"' % (l, DID) for l in agent_labels), "Date": date, "Content-Digest": cd,
         "Signature-Input": ", ".join(inputs), "Signature": ", ".join(sigs)}
    h.update(extra or {})
    return h


# The Web Bot Auth label of accept-additional-ml-dsa-signature-first, copied as published.
wf = V["accept-additional-ml-dsa-signature-first"]["headers"]
def member(field, label):
    for part in re.split(r",\s*(?=[a-z0-9_*.\-]+=)", wf[field]):
        if part.startswith(label + "="):
            return part
    raise SystemExit("no %s member %s" % (field, label))
wba_label = re.match(r"([a-z0-9_*.\-]+)=", wf["Signature-Input"]).group(1)
wba_in, wba_sig = member("Signature-Input", wba_label), member("Signature", wba_label)
wba_extra = {k: v for k, v in wf.items() if k.lower() == "signature-agent"}

vectors = []

# P1: sig1 Agent-DID invalid, sig2 Agent-DID valid.
i1, s1, b1 = sig("sig1", "v4twolabelsbad", CLOCK - 10, CLOCK + 50, good=False)
i2, s2, b2 = sig("sig2", "v4twolabelsgood", CLOCK - 10, CLOCK + 50)
vectors.append({"id": "proposed-accept-second-agent-did-label-valid",
                "rule": "6.5 / anti-replay guide 'Verifying' item 1 ('some label carries the full profile')",
                "description": "Two Agent-DID signatures under sig1 and sig2 on one request. sig1 is well formed but does not verify; sig2 is valid. Accepted if any valid Agent-DID label accepts the request, as RFC-001 6.5 states for a label of another profile. Open question: the text does not say this for two Agent-DID labels.",
                "request": dict(req), "headers": headers([i1, i2], [s1, s2], ["sig1", "sig2"]),
                "signatureBase": b2, "expected": True})

# P2: sig1 Agent-DID expired, sig2 Agent-DID signature invalid.
i1, s1, b1 = sig("sig1", "v4firstexpired", CLOCK - 290, CLOCK - 10)
i2, s2, b2 = sig("sig2", "v4secondbadsig", CLOCK - 10, CLOCK + 50, good=False)
vectors.append({"id": "proposed-reject-two-agent-did-labels-first-reason",
                "rule": "anti-replay guide: 'the reason is the one of the first signature with tag=\"agent-did\"'",
                "description": "Two Agent-DID signatures, both rejected: sig1 is expired (created = clock - 290, expires = clock - 10) and sig2 is valid in time but does not verify. The reason is sig1's.",
                "request": dict(req), "headers": headers([i1, i2], [s1, s2], ["sig1", "sig2"]),
                "signatureBase": b1, "expected": False, "reason": "expired"})

# P3: the Web Bot Auth label first, then sig1 Agent-DID with an invalid signature.
i1, s1, b1 = sig("sig1", "v4wbafirstbad", CLOCK - 10, CLOCK + 50, good=False)
vectors.append({"id": "proposed-reject-additional-ml-dsa-first-agent-did-invalid",
                "rule": "anti-replay guide: the reason of the first signature with tag=\"agent-did\"; RFC-001 6.5 Web Bot Auth label",
                "description": "accept-additional-ml-dsa-signature-first with the Agent-DID signature replaced by one that does not verify. The Web Bot Auth label comes first and is not an Agent-DID signature, so the reason is the Agent-DID label's (signature_invalid), not tag_mismatch.",
                "request": dict(req), "headers": headers([wba_in, i1], [wba_sig, s1], ["sig1"], wba_extra),
                "signatureBase": b1, "expected": False, "reason": "signature_invalid"})

json.dump({"basedOn": "edisonduran/agent-did fixtures/http-verification-vectors.json at e58c1622 (main, v1.0.0 candidate): same keys, DID, clock, Date and body; Web Bot Auth label from accept-additional-ml-dsa-signature-first",
           "vectors": vectors}, open(out, "w"), indent=1, ensure_ascii=False)
print(len(vectors), "proposed")

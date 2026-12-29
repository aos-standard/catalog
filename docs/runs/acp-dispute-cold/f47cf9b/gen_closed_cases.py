"""Six cases for Section 4.4's recomputation, which the 34 cases at f47cf9b do not reach. Base record: case D0."""
import base64, copy, hashlib, json, sys
base = next(c for c in json.load(open(sys.argv[1], encoding="utf-8"))["cases"] if c["id"] == "D0")["input"]
b64 = lambda b: base64.urlsafe_b64encode(b).decode().rstrip("=")
h = lambda t: b64(hashlib.sha256(t.encode("ascii")).digest())
def mandate(kind):
    jwt = ".".join([b64(b'{"alg":"ES256","typ":"dc+sd-jwt"}'), b64(json.dumps({"vct": kind}).encode()), b64(b"not a real signature")])
    disc = b64(json.dumps(["salt", "k", kind]).encode())
    return {"text": f"{jwt}~{disc}~", "sdk": h(jwt), "earlier": h(f"{jwt}~{disc}~")}
C, P = mandate("checkout"), mandate("payment")
def case(id, note, expect, *, co=None, pa=None, stated=("m_c91e", "m_p4b2"), refs):
    i = copy.deepcopy(base); r = i["record"]
    r["checkout_mandate_hash"], r["payment_mandate_hash"] = stated
    if co: r["closed_checkout_mandate"] = co["text"]
    if pa: r["closed_payment_mandate"] = pa["text"]
    r["checkout_receipt"]["reference"], r["payment_receipt"]["reference"] = refs
    return {"id": id, "input": i, "expect": expect, "note": note}
ok = lambda f: {"eligible": True, "not_eligible": None, "reference_form": f}
broken = {"eligible": False, "not_eligible": "authorization_chain_broken"}
cases = [
 case("G1", "both closed mandates present; references are the hash of the issuer-signed JWT alone", ok("sdk"), co=C, pa=P, stated=(C["sdk"], P["sdk"]), refs=(C["sdk"], P["sdk"])),
 case("G2", "both closed mandates present; references are in the sd_hash manner", ok("earlier"), co=C, pa=P, stated=(C["earlier"], P["earlier"]), refs=(C["earlier"], P["earlier"])),
 case("G3", "references equal the stated hashes, but the closed mandates presented hash to other values", broken, co=C, pa=P, refs=("m_c91e", "m_p4b2")),
 case("G4", "stated hashes are wrong; references match the recomputed ones, which replace them", ok("sdk"), co=C, pa=P, refs=(C["sdk"], P["sdk"])),
 case("G5", "no closed mandate; stated hashes used", ok("stated"), refs=("m_c91e", "m_p4b2")),
 case("G6", "only the closed Checkout Mandate is present, so one hash is recomputed and one is stated; the text does not say which reference_form to return, so none is expected", {"eligible": True, "not_eligible": None}, co=C, stated=(C["sdk"], "m_p4b2"), refs=(C["sdk"], "m_p4b2")),
]
json.dump({"description": "Section 4.4 recomputation cases for PR #316 at f47cf9b. CC0-1.0.", "cases": cases}, open(sys.argv[2], "w"), indent=1)

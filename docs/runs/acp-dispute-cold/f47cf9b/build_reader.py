"""Builds acp_dispute_check_f47cf9b.py from the frozen 089d8f9 reader. Every replacement must match exactly once."""
import sys
s = open(sys.argv[1], encoding="utf-8").read()
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:60])
    s = s.replace(a, b)
rep('"""acp_dispute_check_089d8f9 — the db04871 reader (sha256 2a5f878e...) brought to the RFC text at 089d8f9.\n',
'''"""acp_dispute_check_f47cf9b — the 089d8f9 reader (sha256 b519d178...) brought to the RFC text at f47cf9b.

Four edits, each named below; everything else is the frozen 089d8f9 reader.
  E-4.4a §4.4: transaction_id == checkout_hash; checkout_receipt.reference == checkout_mandate_hash;
         payment_receipt.reference == payment_mandate_hash. This replaces R1's "all three equal checkout_hash".
  E-4.4b §4.4: a closed mandate that is present is hashed and the result replaces the stated hash. Two forms are
         tried: `sdk` (issuer-signed JWT alone) and `earlier` (sd_hash manner). A match with neither breaks the chain.
         The form is returned per receipt, and as `reference_form` when both receipts have the same one.
  E-4.4c §4.4: when the record has `currency`, every amount in the determination must use it.
  E-7.4c §7.4(3): any completed refund, credit or price_adjustment that applies to the line defeats the canceled
         branch, so one that carries no amount now counts as touching the line (with a credit of 0).
New readings:
  R10    `earlier`: SHA-256 over the issuer-signed JWT and its disclosures, each followed by "~", without a trailing
         key-binding JWT (RFC 9901 sd_hash input). Both forms are base64url without padding.
  R11    §4.4/§4.5 have one `reference_form` for two receipts. When the two forms differ this reader returns null.
Not implemented: §4.6/§5.4 settlements; §7.4a evidence packs.

The 089d8f9 header follows.

acp_dispute_check_089d8f9 — the db04871 reader (sha256 2a5f878e...) brought to the RFC text at 089d8f9.
''')
rep("import hashlib\nimport json", "import base64\nimport hashlib\nimport json")
a = s.index("def chain_ok("); b = s.index("def approval_bound(")
s = s[:a] + '''def _b64_sha256(text: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(text.encode("utf-8")).digest()).rstrip(b"=").decode("ascii")


def _reference_form(reference: Any, stated: Any, closed: Any) -> str | None:
    """How `reference` is matched: sdk, earlier or stated; None when it is not (E-4.4a, E-4.4b)."""
    if not isinstance(reference, str) or not reference:
        return None
    if closed is None:
        return "stated" if reference == stated else None
    if not isinstance(closed, str):
        return None
    if reference == _b64_sha256(closed.split("~", 1)[0]):
        return "sdk"
    if "~" in closed and reference == _b64_sha256(closed[: closed.rindex("~") + 1]):  # R10
        return "earlier"
    return None


def chain_forms(record: dict) -> dict[str, str] | None:
    """The form per receipt when all three §4.4 checks hold, else None."""
    h = record.get("checkout_hash")
    if not isinstance(h, str) or not h or _obj(record.get("payment_mandate")).get("transaction_id") != h:
        return None
    forms = {}
    for name in ("checkout", "payment"):
        form = _reference_form(_obj(record.get(f"{name}_receipt")).get("reference"),
                               record.get(f"{name}_mandate_hash"), record.get(f"closed_{name}_mandate"))
        if form is None:
            return None
        forms[name] = form
    return forms


''' + s[b:]
rep('''"window_evaluated": opened_at is not None}
    if not chain_ok(record):''', '''"window_evaluated": opened_at is not None, "reference_form": None, "reference_forms": None}
    forms = chain_forms(record)
    if forms is None:''')
rep('''        return out
    for key in ("checkout_receipt", "payment_receipt"):''', '''        return out
    out["reference_forms"] = forms
    out["reference_form"] = forms["checkout"] if forms["checkout"] == forms["payment"] else None  # R11
    for key in ("checkout_receipt", "payment_receipt"):''')
rep('''        if not isinstance(amt, int) or isinstance(amt, bool):
            continue
''', '''        if not isinstance(amt, int) or isinstance(amt, bool):
            amt = 0  # E-7.4c: still an adjustment that applies to the line
''')
rep('''    if not decision.get("eligible"):  # E-4.5b''', '''    currency = record.get("currency")
    if currency is not None:  # E-4.4c
        amounts = [_obj(r).get("amount") for r in det.get("per_line") or []]
        amounts.append(_obj(det.get("fee_disposition")).get("amount"))
        if any(isinstance(x, dict) and x.get("currency") != currency for x in amounts):
            problems.append("currency_differs")
    if not decision.get("eligible"):  # E-4.5b''')
rep("Usage: acp_dispute_check_089d8f9.py", "Usage: acp_dispute_check_f47cf9b.py")
open(sys.argv[2], "w", encoding="utf-8").write(s)

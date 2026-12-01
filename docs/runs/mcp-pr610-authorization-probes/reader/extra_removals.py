"""Extra rule removals for modelcontextprotocol/conformance#610, written before the pull request's code was read.
(The pull request body had been read.) Each entry: (name, aimed_at, old text, new text) against mcp_as_v1.py."""
STATE_LINE = '        if state is not None:\n            q["state"] = state\n        return _redirect(ruri, q)\n    if dup:'
def _state(new):
    return new + '        return _redirect(ruri, q)\n    if dup:'
EXTRA = [
 ("state missing from every error redirect", "error-redirect-state", STATE_LINE, _state("")),
 ("state missing only from the missing-code_challenge error", "error-redirect-state", STATE_LINE,
  _state('        if state is not None and desc != "code_challenge required":\n            q["state"] = state\n')),
 ("state missing only from the unsupported_response_type error", "error-redirect-state", STATE_LINE,
  _state('        if state is not None and code != "unsupported_response_type":\n            q["state"] = state\n')),
 ("state changed in error redirects", "error-redirect-state", STATE_LINE,
  _state('        if state is not None:\n            q["state"] = state[:8]\n')),
 ("state sent twice in error redirects", "error-redirect-state", STATE_LINE,
  _state('        if state is not None:\n            q["state"] = state\n            return _redirect(ruri, list(q.items()) + [("state", state)])\n')),
 ("no code_challenge: code issued, and any code_verifier accepted for it", "pkce-downgrade",
  None, None),   # two edits, see DOWNGRADE
 ("redirect_uri path matched by prefix (registered path plus anything)", "redirect-uri-exact",
  "g.path == rr.path and", "g.path.startswith(rr.path) and"),
 ("redirect_uri path matched by prefix at a / boundary only", "redirect-uri-exact",
  "g.path == rr.path and", "(g.path == rr.path or g.path.startswith(rr.path + '/')) and"),
 ("redirect_uri query not compared", "redirect-uri-exact (listed as not in the pull request)",
  "g.query == rr.query and ", ""),
]
DOWNGRADE = [
 ('    if cc is None:\n        return err("invalid_request", "code_challenge required")      # R4: required for every client\n    if ccm != "S256":',
  '    if cc is None:\n        cc, ccm = "A" * 43, "S256"\n        p["_nochallenge"] = "1"\n    if ccm != "S256":'),
 ('"iat": time.time(), "used": False,', '"iat": time.time(), "nochallenge": "_nochallenge" in p, "used": False,'),
 ('    if b64u(hashlib.sha256(cv.encode("ascii")).digest()) != rec["challenge"]:',
  '    if not rec["nochallenge"] and b64u(hashlib.sha256(cv.encode("ascii")).digest()) != rec["challenge"]:'),
]
def apply(src, entry):
    edits = DOWNGRADE if entry[2] is None else [(entry[2], entry[3])]
    for a, b in edits:
        assert src.count(a) == 1, (entry[0], src.count(a))
        src = src.replace(a, b, 1)
    return src

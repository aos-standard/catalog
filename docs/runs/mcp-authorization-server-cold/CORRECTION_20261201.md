# Correction (2026-12-01)

`proposed/proposed_checks.json` and `reader/proposed.py` say that the wrong-`client_secret` check needs no browser step
because "client authentication precedes the grant". I can't find that order in draft-ietf-oauth-v2-1-13. It is how
the server in this record is written. The probe sends a made-up code. A conforming server that looks up the code
first answers `invalid_grant`, and so does a server that never checks the secret, so the probe can't tell them apart.

The check needs a fresh authorization code, so it needs one more login. With a fresh code, both conforming orders
answer `invalid_client`, and a server that doesn't check the secret issues a token.

"6 of 6 proposals isolate their rule" is correct for this record's server only. For this proposal, the result depends
on the order of that server's checks. "15 of 22" doesn't change: it uses only the suite's current checks. The
published files are left as they were.

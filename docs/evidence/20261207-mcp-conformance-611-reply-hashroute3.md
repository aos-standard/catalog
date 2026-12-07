---
url: https://github.com/modelcontextprotocol/conformance/issues/611#issuecomment-7472287855
api: https://api.github.com/repos/modelcontextprotocol/conformance/issues/comments/7472287855
created_at: 2026-12-07T05:00:04Z
fetched_at: 2026-12-07T05:00:18Z
body_sha256: 0046bdd903df9ec6c24da4748d1921a8ea298cb40b02fde0f2947c433ffb1efc
note: reply to hashroute3 on the three scope questions of the client-secret-wrong check
---
@hashroute3 thank you. That settles all three for me, so here is the table with your answers folded in:

| Response | Result |
|---|---|
| a token is issued | FAILURE |
| `invalid_client` (401 with a matching `WWW-Authenticate` for `client_secret_basic`; 400 or 401 for `client_secret_post`) | SUCCESS |
| `client_secret_basic`: refused without the 401 or without a matching `WWW-Authenticate` | FAILURE |
| refused, no token, with an error other than `invalid_client` | WARNING |
| no confidential client configured | SKIPPED |

The check uses a fresh authorization request inside `authorization-code-grant`, not the code from the success path.

One reading I'm not sure of: the 401 rule in §3.2.4 sits under `invalid_client`. If a server answers a wrong secret in the `Authorization` header with another error (say 400 `invalid_grant`), I've put that under the 401 row as FAILURE, not WARNING. If you or the maintainers read it the other way, I'll move it.

I'll wait for #601 / #602 and for a maintainer to agree on this scope before writing anything.

Disclosure: drafted with AI assistance (Claude).

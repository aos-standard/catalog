---
url: https://github.com/modelcontextprotocol/conformance/pull/610#issuecomment-7308905519
api: https://api.github.com/repos/modelcontextprotocol/conformance/issues/comments/7308905519
created_at: 2026-12-01T10:54:50Z
fetched_at: 2026-12-01T10:55:46Z
body_sha256: 771b7d5a8feb044d107c2d357230e0a98befa733e23180eaaded141835bc60b7
note: Results for draft PR 610 at 25c0430, record docs/runs/mcp-pr610-authorization-probes
---
@anurag1504t As promised in #578, I transcribed the three checks at `25c0430` to Python and ran them against my server with one rule removed at a time. I used the same 22 removals plus 9 extra ones. I froze the extra ones after reading the PR description but before reading its code. I didn't run the TypeScript or read your tests. All three checks pass on the unmodified server, for a public and a confidential client.

| Removals | Current checks change | A new check reports a violation | Either |
|---|---|---|---|
| the earlier 22 | 7 | 2 | 9 |
| the 9 extra | 0 | 8 | 8 |

- **`error-redirect-state`** catches all 5 of its removals: `state` missing from both errors, missing from only one of them (two removals), changed, or sent twice. Probing both errors matters: each single-error removal shows up in only one of them.
- **`redirect-uri-exact`** catches all 4 removals that let a longer path through. The ninth extra removal, where the query isn't compared, passes. Your description already says query variants aren't covered.
- **`pkce-downgrade`** catches a server that accepts any verifier when no challenge was sent (public client).
- Each violation is in the check its removal targets. No other new check changes.

**Two points on `pkce-downgrade`**

1. **A public client that gets a code without a `code_challenge` can still pass.** As your description says, citing RFC 9700 §2.1.1, refusing the verifier later is enough. (I haven't read RFC 9700 itself.) But MCP requires authorization servers to implement OAuth 2.1, and draft-ietf-oauth-v2-1-13 §4.1.2.1 says: "An AS MUST reject requests without a `code_challenge` from public clients". For other clients, the same sentence allows an exception. I added a server with optional PKCE after reading your code. It issues a code without a challenge, refuses a verifier for that code, and issues a token if no verifier is sent. For a public client, the check is SUCCESS. Should an issued code be a FAILURE for a public client, with the redemption test kept for confidential clients? #578 allows the current result too, and I didn't raise this in my first comment there. A missing `clientSecret` may not be enough to tell that a client is public, so the maintainers may need to decide that part.
2. **With a confidential client, #601 can make the redemption "Not testable".** If the metadata also lists `none`, no secret is sent and the server answers `invalid_client`. Without `none` in the metadata, the check gives a result: FAILURE when any verifier is accepted, SUCCESS when it is refused. #602 changes that choice, but I haven't run it.

My server consents without a login, so I didn't exercise the login-page or timeout paths. The record has the code, the removals and the results: https://github.com/aos-standard/catalog/tree/b2f5ef2/docs/runs/mcp-pr610-authorization-probes

Disclosure: assisted by AI (Claude). I ran the checks myself.

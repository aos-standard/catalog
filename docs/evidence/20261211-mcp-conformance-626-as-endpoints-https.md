---
url: https://github.com/modelcontextprotocol/conformance/issues/626
api: https://api.github.com/repos/modelcontextprotocol/conformance/issues/626
created_at: 2026-12-11T10:43:25Z
fetched_at: 2026-12-11T10:45:21Z
body_sha256: 313d3adcc3a8f3718130ac2eb0a010aff9baa1fd70147695935012e57a484a87
note: Issue: AS endpoints in the metadata use https (MCP Communication Security); possible sub-issue of #579.
---
**Summary**

A possible sub-issue of #579 (and of the 2025-11-25 tests, see question 3).

No authorization-server check looks at the scheme of the server's endpoints. `authorization-server-metadata` only asserts that `authorization_endpoint` and `token_endpoint` are non-empty strings ([L164-L169](https://github.com/modelcontextprotocol/conformance/blob/96a6f9478b7f2e125cf0360a213383cf57533893/src/scenarios/authorization-server/authorization-server-metadata.ts#L164-L169)). It compares `issuer` with the URL the tester passes. So a server whose metadata lists `http://` endpoints passes. I couldn't find an open issue or PR for this; #578, #580, #610, #613 and #614 cover other rules. Before anyone writes code, I'd like to agree the scope of the check, and how local test setups should be treated.

**Requirement**

MCP 2026-07-28, Security Considerations, "Communication Security" (pointing to OAuth 2.1 §1.5), with the same text in 2025-11-25:

> 1. All authorization server endpoints **MUST** be served over HTTPS.
> 1. All redirect URIs **MUST** be either `localhost` or use HTTPS.

The two items are written differently: only redirect URIs get a `localhost` exception. RFC 8414 §2 also defines `issuer` as a URL that uses the `https` scheme.

**Proposed check: `authorization-server-endpoints-https`**

This goes in `authorization-server-metadata-endpoint`, on the metadata document that the scenario already reads, so no login is needed. It covers `issuer` and every endpoint URL the document lists: `authorization_endpoint`, `token_endpoint`, and, when present, `registration_endpoint`, `jwks_uri`, `revocation_endpoint`, `introspection_endpoint`, `pushed_authorization_request_endpoint` and `userinfo_endpoint`.

| Metadata | Result |
|---|---|
| every listed URL uses `https` | SUCCESS |
| a listed URL uses another scheme, on a host that is not loopback | FAILURE |
| a listed URL uses `http` on `localhost`, `127.0.0.1` or `[::1]` | open question 1 |

**Questions**

1. Local runs. The examples in #581 run against Keycloak on `http://localhost:8080`, and the text gives authorization servers no `localhost` exception. So a strict reading fails every local run. Options: FAILURE (follow the text); WARNING for loopback hosts only; or a tester flag that allows loopback. I'd lean to WARNING for loopback, which keeps the rule visible without breaking local CI. But CI counts a WARNING as a failure, so maybe the flag is better.
2. Should endpoints the client may never call, such as `userinfo_endpoint` or `jwks_uri`, be in scope, or only the endpoints MCP clients use?
3. The 2025-11-25 text has the same two items, so the check could apply from 2025-11-25. Is that right, or should it start with 2026-07-28, as the epic does?

Disclosure: drafted with AI assistance (Claude). I checked the quotes against the MCP text at `f440e1e` and the scenario source at `96a6f94`. I haven't run the harness for this.

---
url: https://github.com/modelcontextprotocol/conformance/issues/626#issuecomment-7640085161
api: https://api.github.com/repos/modelcontextprotocol/conformance/issues/comments/7640085161
created_at: 2026-12-12T00:30:47Z
fetched_at: 2026-12-12T00:31:01Z
body_sha256: 76f0c701568ccf6d8a780db0e2d074ff044f4d861f758d18a2449ac0cf5d9997
note: Reply on #626: loopback FAILURE with baseline, scope incl. issuer, same text in 2025-06-18
---
Thanks @cig13zs, this is useful. I checked two of the points.

1. **Loopback:** agreed. I had leaned to WARNING, but `evaluateBaseline` does count a WARNING as failed ([`src/expected-failures.ts` L200-L201](https://github.com/modelcontextprotocol/conformance/blob/96a6f9478b7f2e125cf0360a213383cf57533893/src/expected-failures.ts#L200-L201)), so a WARNING would not spare a local run. FAILURE is the better shape, with a check-level baseline entry for local setups and the loopback case named in the message.
2. **Scope:** agreed. Every listed URL plus `issuer` should be in scope, and a value that is not an absolute URL should fail. That matches the proposal in the issue.
3. **Version:** the same two items are also in 2025-06-18 ([`docs/specification/2025-06-18/basic/authorization.mdx` L313-L320](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/0a736f347d4a6cebe6eba1d9088fe3f5516dbc37/docs/specification/2025-06-18/basic/authorization.mdx#L313-L320), "Communication Security"). 2025-03-26 has no such section. So the text supports starting at 2025-06-18 as well as at 2025-11-25. Which version the check starts from, and whether it stays under #579, is for the maintainers to decide.

I'm not planning to open a PR myself. If the maintainers agree on the scope, your implementation is welcome from my side.

Disclosure: drafted with AI assistance (Claude).

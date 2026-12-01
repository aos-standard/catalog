# MCP conformance #610 at `25c0430`: three authorization-endpoint checks against one-rule removals

[modelcontextprotocol/conformance#610](https://github.com/modelcontextprotocol/conformance/pull/610) (draft) adds
`pkce-downgrade`, `error-redirect-state` and `redirect-uri-exact`. This record transcribes the three checks to Python
and runs them against the frozen authorization server (AS) and the 22 rule removals of
[`mcp-authorization-server-cold`](../mcp-authorization-server-cold/), plus 9 extra removals. The AS is unchanged
(sha256 `7d1e05ff…`). No TypeScript was run.

The extra removals were frozen before the pull request's code was read, but **after its body was read**, so they are
not blind to what the checks do. `FREEZE.txt` has the hashes and the order.

## Result

On the frozen AS, all three checks are SUCCESS for the public and the confidential client.

| Removals | Current checks change | A new check reports a violation | Either |
| --- | --- | --- | --- |
| the earlier 22 | 7 | 2 | 9 |
| the 9 extra | 0 | 8 | 8 |

- **`error-redirect-state`: 5 of 5.** `state` missing from every error redirect, missing from only one of the two
  probed errors (two removals), changed, or sent twice.
- **`redirect-uri-exact`: 4 of 4 path removals**, two from the earlier 22 and two extra. The ninth extra removal, where
  the query isn't compared, changes nothing. The pull request says query variants are not covered.
- **`pkce-downgrade`:** it fails a server that accepts any `code_verifier` when there was no challenge (public client).
  The earlier removal "`code_challenge` not required" still passes for a public client: a code is issued, and the
  verifier is then refused. For the confidential client it is "Not testable" because of #601 (below).
- Each reported violation is in the check the removal is aimed at. No other new check changes.

## Follow-up: PKCE optional, by client type

These servers were written **after** the code was read and the first run was seen. The second and third issue a code
without a `code_challenge`, refuse a verifier for it, and issue a token when no verifier is sent.

| Server | Public client | Confidential, `none` advertised | Confidential, `none` not advertised |
| --- | --- | --- | --- |
| frozen AS | SUCCESS | SUCCESS | SUCCESS |
| PKCE optional for every client | **SUCCESS** (code and token issued) | Not testable | SUCCESS |
| PKCE optional for confidential clients only | SUCCESS (no code) | Not testable | SUCCESS |
| any verifier accepted when there was no challenge | FAILURE | Not testable | FAILURE |

- **Public client.** draft-ietf-oauth-v2-1-13 §4.1.2.1: "An AS MUST reject requests without a `code_challenge` from
  public clients". For other clients the same sentence allows an exception. The second server breaks the rule for
  public clients and passes. #578 and #610 allow this result on purpose, from RFC 9700 §2.1.1.
- **Confidential client.** When `none` is advertised, the scenario sends no secret (#601). The token request is
  refused with `invalid_client`, so the check can't see why. Without `none` in the metadata, the check gives a result.
  #602 changes that choice. It was read but not transcribed or run.

## Reproduce

```
python3 -B reader/smoke_extra.py reader/mcp_as_v1.py
python3 -B reader/run610.py reader/mcp_as_v1.py run610.json
python3 -B reader/followup610.py reader/mcp_as_v1.py followup610.json
```

Python 3 standard library only. Random values differ between runs. The statuses do not. "Not testable" is a FAILURE
status in the harness (`untestableCheck`, #248). It is kept apart here as `NOT_TESTABLE`, and it isn't counted as a
violation.

## Limits

The same author wrote the AS, the removals and the transcription. The AS is in-process and consents without a login,
so the login-page and timeout branches were not exercised. The harness and its tests were not run, and the pull
request's test files were not read. The results are for head `25c0430` only. CC0.

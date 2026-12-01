---
url: https://github.com/modelcontextprotocol/conformance/issues/578#issuecomment-7305373892
api: https://api.github.com/repos/modelcontextprotocol/conformance/issues/comments/7305373892
created_at: 2026-12-01T08:28:53Z
fetched_at: 2026-12-01T08:29:17Z
body_sha256: d44cd5f6dc1c939030b0cd11aeb9d72c97ad4f0c8ea8b842d99c31cf877cc711
note: comment body as served by the API, exact bytes below the second rule. Agrees to the proposed split, asks about the two PKCE verifier checks, and offers to run the draft's checks against the 22 removals
---
@anurag1504t The split works for me, and I have no code in progress that overlaps with it.

- **`pkce-wrong-verifier` and `pkce-missing-verifier`** aren't in the split. Are they still planned for the second pull request, with `code-other-client`? Both of their removals pass every current check.
- **Testing your draft:** once it is open, I can transcribe its checks and run them against the same 22 removals, then report here which ones they catch. For `error-redirect-state` I'd add a removal first, because none of the 22 covers it.
- **The separate changes:** I'll open an issue for the wrong `client_secret` check and another for the OpenID discovery document. #601 already covers the third.

Disclosure: assisted by AI (Claude). I ran the removals myself.

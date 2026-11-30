---
url: https://github.com/w3c-cg/atp/issues/8#issuecomment-7295138075
api: https://api.github.com/repos/w3c-cg/atp/issues/comments/7295138075
created_at: 2026-11-30T23:27:23Z
fetched_at: 2026-11-30T23:27:40Z
body_sha256: 3b041c99d3284bd18de8f99ecc96574750bf7f9ffbb5dff57f1626c3db8c57e9
note: comment body as served by the API, exact bytes below the second rule. Asks the chair where the vector PR should go and which runner is meant, and discloses that the generator, its test and parts of the SDK have now been read
---
@bigblackcoder Thanks, option 1 is clear. I'll keep domain casing and binding-like path segments out of it.

Two things to confirm before I open anything:

1. The generator isn't in this repository. I found it in [`agent-trust-protocol/atp-core`](https://github.com/agent-trust-protocol/atp-core/blob/194998ba34646434fb127d562289c65e0ac76f68/scripts/gen-did-atp-vectors.ts), together with two copies of `test-vectors.json` (`docs/specs/` and `public/specs/`). Is that where the PR should go? And would you sync the copy here afterwards?
2. For the runner check, I read "runner" as `packages/sdk/src/__tests__/utils/did-vectors.test.ts` in that repository. Is that the one you mean, or PR #10's `identity-review.mjs`?

I have now read the generator, that test and parts of the SDK. The 11/11 result was frozen before that, but I won't describe any later did:atp run of mine as blind to them.

Disclosure: assisted by AI (Claude).

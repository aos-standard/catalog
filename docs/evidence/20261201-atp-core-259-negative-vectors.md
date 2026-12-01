---
url: https://github.com/agent-trust-protocol/atp-core/pull/259
api: https://api.github.com/repos/agent-trust-protocol/atp-core/issues/259
created_at: 2026-12-01T08:33:48Z
fetched_at: 2026-12-01T08:34:11Z
body_sha256: 5b8255a4aad7a1f4ee6f90a696f91537959bf76e4198aa1a3d1903a07bc84a0c
note: pull request body as served by the API, exact bytes below the second rule. Draft PR at head acbb572df00863bdd0dec8758980b880bc0fbfa2: four negative did:atp vectors asked for in w3c-cg/atp#8; the generator and the tests were not run
---
## Description

Adds four negative `did:atp` vectors, as agreed in w3c-cg/atp#8 ([option 1](https://github.com/w3c-cg/atp/issues/8#issuecomment-7266116409), [location and runner](https://github.com/w3c-cg/atp/issues/8#issuecomment-7299548548)):

- `invalidIdentifiers`: an uppercase method name, an `e1_` fingerprint with a character outside base64url, and binding segments with no path segment before them.
- `invalidPairwiseInputs` (new group): a 31-byte master secret. It uses the pinned KAT's domain, peer and fill byte, so only the length differs.

The generator checks that each new case is refused before it writes the file. For the short secret it also checks that the refusal is about the length. `did-vectors.test.ts` gets the same check for `invalidPairwiseInputs`; the new identifiers are picked up by the existing loop. No SDK code changes.

`docs/specs/` and `public/specs/` get the same file. The copy in `w3c-cg/atp` is not part of this PR; it will be synced separately after this lands. Domain casing and binding-like path segments are left for separate review threads.

## Type of Change

- [x] New feature (test vectors and tests only)

## Testing

**I have not run the generator or the tests, so the two JSON files are not the generator's output yet.** I built them outside the repository, by adding the same four cases to the current file. Rewriting the current file unchanged with the same serializer reproduces it byte for byte. The values equal the ones in the [published proposal](https://github.com/aos-standard/catalog/tree/main/docs/runs/w3c-atp-did-cold/proposed). From reading `did.ts`, `crypto.ts` and `packages/did-atp/src/index.ts`, I expect all four to be refused.

Please run these before merging. If `vectors:check` reports a difference, run `npm run vectors`, use its output, and copy it to `public/specs/did-atp/`:

```
npm run vectors:check
npm run conformance:did
```

## Note on independence

My 11/11 result in w3c-cg/atp#8 was frozen before I opened the generator, the tests or the SDK. I opened them on 2026-11-30 (UTC) to prepare this PR, so I won't describe any later run of mine as blind to them.

Disclosure: assisted by AI (Claude).

🤖 Generated with [Claude Code](https://claude.com/claude-code)

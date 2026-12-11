---
url: https://github.com/edisonduran/agent-did/issues/331
api: https://api.github.com/repos/edisonduran/agent-did/issues/331
created_at: 2026-12-11T10:43:21Z
fetched_at: 2026-12-11T10:45:20Z
body_sha256: 3b29220df1ad031f61200322b5a4aac277df8b07b5c31d7481b4a4a18f134ce5
note: Issue: rerun on main e58c162 (96/98) and 3 proposed vectors for requests with two Agent-DID signatures.
---
I reran the HTTP verification vectors on main at `e58c162` (98 vectors), before the `v1.0.0` tag. Record: [`rerun-main-e58c162/`](https://github.com/aos-standard/catalog/tree/a01313d/docs/runs/agent-did-rfc001-cold/rerun-main-e58c162).

The frozen rc.5 reader gives 96/98 verdicts. It handles the #325 pair as intended: it ignores the Web Bot Auth label whether it comes first or second, and parses the 2420-byte filler. `accept-url-ipv6-host` (#307) rejects it, as it should. The reader drops the brackets from `@authority`, the defect that vector was added for. With only that line fixed, it scores 97/98. The remaining difference is the rc.5 reading of `0x5d.0xb8.0xd8.0x22`, which #306 settled.

**Requests with more than one signature.** The #325 vectors are the only ones with two labels, and both carry one valid Agent-DID signature. So three rules of §6.5 and the guide's reason rule are not pinned. A verifier that breaks any one of them still passes all 98 vectors:

1. It checks only the first Agent-DID label, so a request whose `sig1` fails and whose `sig2` is valid is rejected.
2. When two Agent-DID labels both fail, it reports the reason of the last one. The guide says "the reason is the one of the first signature with `tag="agent-did"`".
3. When a Web Bot Auth label comes first and the Agent-DID signature fails, it reports `tag_mismatch`. The guide's rule gives the Agent-DID label's reason.

Three proposed vectors, in [`proposed_http_vectors_v4.json`](https://github.com/aos-standard/catalog/blob/a01313d/docs/runs/agent-did-rfc001-cold/rerun-main-e58c162/proposed/proposed_http_vectors_v4.json), cover these. They use the fixture's own keys, DID, clock, `Date` and body, and the Web Bot Auth label is copied from `accept-additional-ml-dsa-signature-first`. A failing signature is a real Ed25519 signature over the base with the nonce changed. Each label has one cause of failure, so the reasons don't depend on the order of checks. Each of the three mutants above fails exactly one of them.

- `proposed-accept-second-agent-did-label-valid`: `sig1` fails, `sig2` is valid, accepted.
- `proposed-reject-two-agent-did-labels-first-reason`: `sig1` expired, `sig2` fails, `expired`.
- `proposed-reject-additional-ml-dsa-first-agent-did-invalid`: the #325 `-first` vector with a failing Agent-DID signature, `signature_invalid`.

**One question, on the first vector.** §6.5 says a verifier "ignores that signature when another label carries a valid Agent-DID signature", about a label of another profile. The guide's item 1 says "some label carries the full profile". Neither says what happens when the label that fails is itself an Agent-DID signature. I read it as "any valid Agent-DID label accepts". If the intent is that the first Agent-DID label decides, flip that vector's `expected`; it separates the two readings either way. A sentence in §6.5 would settle it.

None of this blocks the tag; take, reshape or drop the vectors as you like.

Disclosure: assisted by AI (Claude). The readers and the vectors are mine, so this measures the fixture against my reading of the text. I did not run the SDKs.

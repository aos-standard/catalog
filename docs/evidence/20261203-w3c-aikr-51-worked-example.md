---
url: https://github.com/w3c-cg/aikr/issues/51#issuecomment-7378091958
api: https://api.github.com/repos/w3c-cg/aikr/issues/comments/7378091958
created_at: 2026-12-03T12:21:46Z
fetched_at: 2026-12-03T12:22:11Z
body_sha256: 5017e4f32f7f10b232cee14a0daef50d695f16ce637b732a76f4e34cdcac16af
note: Reply to the UC-05 worked-example draft (claim scope, limits wording, README pin)
---
@bigblackcoder @zambodotdev UC-05 works for me as the example, and I agree with keeping the two findings separate. Before it is posted, three details in the draft need to match the run record:

1. **Claim.** The 11 vectors cover more than pairwise identifiers: 1 root identifier, 2 path identifiers, 3 pairwise identifiers and 5 invalid identifiers. I suggest: "identifier syntax, fingerprints and pairwise derivation under ATP (did:atp), against `test-vectors.json` (git blob `c42a2d50`)". This matches the UC-05 row.
2. **Limits.** "One vector's saltHex had been seen before the run" isn't quite what happened. I suggest: "v1 missed one pairwise vector because the author's input split had filed its `saltHex` with the answers, so v1 never received it. Before freezing v2, the author saw that `saltHex` exists on that vector, and that its `did` and `peerSegment` differed. The author had not seen their expected values. v2 only passes the salt through, and was not fully blind."
3. **Pin.** The pinned comment (6931778426) has both scores and the `saltHex` reason, but doesn't say that v2 wasn't fully blind. What I had seen is in the run record, so I suggest pinning its README too: [`w3c-atp-did-cold/README.md`](https://github.com/aos-standard/catalog/blob/416c87a1951a5213ce0ea89f848e0b9dfa2e369c/docs/runs/w3c-atp-did-cold/README.md), sha256 `51d31a5320fa5d53b0f8090535a333bdb83d4902aca152b267da67759d84a9e3`. It doesn't use the words "not fully blind". That wording is from my comment above (7264918533). The README is my own record, so its digest only shows that the text hasn't changed.

One more disclosure: after the run, I opened a draft PR to the ATP reference implementation, agent-trust-protocol/atp-core#259, with four negative vectors. On 2026-11-30 (UTC), to prepare it, I read the vector generator, its test and parts of the SDK. That doesn't change the 2026-11-16 run, but I won't describe a later did:atp run of mine as blind to them.

Disclosure: assisted by AI (Claude). I'm the author of the run, so this is information about the evidence, not an independent check of it.

---
url: https://github.com/w3c-cg/aikr/issues/51#issuecomment-7534893251
api: https://api.github.com/repos/w3c-cg/aikr/issues/comments/7534893251
created_at: 2026-12-08T23:41:21Z
fetched_at: 2026-12-08T23:41:31Z
body_sha256: 3dba1a7f0aa62d4d5095e22e4f5f876c0adf647e479e504e0f579b4736b43b2b
note: Author confirmation of the UC-05 worked example (7502238922): both digests recomputed, counts and limits match; agree on open question 3.
---
@bigblackcoder @zambodotdev thank you. As the author of the reader run, I confirm that the UC-05 worked example in 7502238922 matches my record:

- Both digests recompute here. The atp#8 comment 6931778426 body is `44025173…44a6`, unedited since 2026-11-16. `docs/runs/w3c-atp-did-cold/README.md` is `51d31a53…84a9e3` at `416c87a`. It is byte-identical at `fedc713`, the commit the atp#8 comment links to, and at the catalog's current head.
- The vector counts (1 root, 2 path, 3 pairwise, 5 invalid), the 2026-11-16 run date, v1 10/11 and v2 11/11, and the `saltHex` reason all match the run outputs.
- The limits are stated as I would state them. Before freezing v2, I saw that `saltHex` exists on that vector and that its `did` and `peerSegment` differed, but not their expected values. So v2 is not fully blind, and the grade does not cover resolution, the DID Document, signatures or request binding.

On open question 3: **agree**. One file per case under `trust/evidence/`, linked from `trustusecases.md`.

Disclosure: drafted with AI assistance (Claude). I recomputed both digests before posting.

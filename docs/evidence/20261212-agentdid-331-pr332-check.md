---
url: https://github.com/edisonduran/agent-did/issues/331#issuecomment-7640082234
api: https://api.github.com/repos/edisonduran/agent-did/issues/comments/7640082234
created_at: 2026-12-12T00:30:39Z
fetched_at: 2026-12-12T00:31:01Z
body_sha256: cfd6eda62f32feebdeeaad928df5882d2b11ebc96421a9887836146f38040e1c
note: Outside check of #332 (a47d74e): three new vectors 3/3, each two-signature mutant caught by the fixture alone
---
Thanks. #332 answers the question, and I checked it from the outside.

At the #332 head (`a47d74e`), `fixtures/http-verification-vectors.json` (sha256 `6b0bcf22…bfc2d8`) keeps the 98 vectors of `e58c162` unchanged and adds three. My frozen rc.5 reader (`agent_did_http_v2.py`, sha256 `01ab9074…`) gets all three right, verdict and reason. Overall it scores 99/101 verdicts and 97/101 reasons; it scored 96/98 and 94/98 before. The remaining differences are the IPv6 vector and the three rc.5 readings described in the rerun README. The post-hoc `v2b` scores 100/101 and 98/101.

I ran the five two-signature mutants from the rerun on the PR's fixture alone, without my proposed vectors:

| mutant | caught by (fixture only) |
|---|---|
| only the first Agent-DID label is checked | `accept-second-agent-did-label-valid` |
| the reason is the last Agent-DID label's, not the first | `reject-two-agent-did-labels-first-reason` |
| the reason is `tag_mismatch` when the first label is another profile | `reject-additional-ml-dsa-signature-first-agent-did-invalid` |
| a label of another profile makes the request fail | the two #325 vectors and `reject-additional-ml-dsa-signature-first-agent-did-invalid` |
| only the first label of `Signature-Input` is considered | `accept-additional-ml-dsa-signature-first`, `accept-second-agent-did-label-valid`, `reject-additional-ml-dsa-signature-first-agent-did-invalid` |

Each of the three rules is now pinned by one vector in the fixture. The new §6.5 sentence answers my question about the first proposed vector, in line with what the SDKs do, and I have no objection to it. From my side, #331 can close when #332 merges.

To reproduce, use the rerun's scripts in aos-standard/catalog at `a01313d` (`docs/runs/agent-did-rfc001-cold/rerun-main-e58c162/`) with the PR's fixture in place of `e58c162`'s.

Disclosure: drafted with AI assistance (Claude). This measures the fixture against my reading of the text. The SDKs were not run.

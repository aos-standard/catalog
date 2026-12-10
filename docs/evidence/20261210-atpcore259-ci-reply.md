---
url: https://github.com/agent-trust-protocol/atp-core/pull/259#issuecomment-7589928552
api: https://api.github.com/repos/agent-trust-protocol/atp-core/issues/comments/7589928552
created_at: 2026-12-10T14:49:19Z
fetched_at: 2026-12-10T14:49:32Z
body_sha256: 5f29c26ec204834fd7e3f1facf8c5b9652a3b20f54b8889609278688f451e4e9
note: Reply to the chair on PR #259: conformance:did suites pass in CI run 46608092557; failures come from main; vectors:check requested from the maintainer.
---
@bigblackcoder thank you, and for re-running CI. I don't run the repository's toolchain locally: my side of this work is clean-room readers written from the spec text, so I keep a full `npm install` of the repo out of it. Here is what I can point to instead, and the one thing still open.

From the run you started on `acbb572` (CI run 46608092557), the six suites that `conformance:did` selects all pass in both jest runs: `did`, `resolver`, `did-v2`, `operations`, `did-pairwise` and `did-vectors`. The job fails afterwards, at the `npm audit` step. Python DID primitives fails only on `interop (3.9)`, because 3.9 is not available on Ubuntu 26.04. Both come from main, which this branch is 9 commits behind, and main has been green since then. I'll update the branch once you say it's a good moment.

Still open: `vectors:check` is not part of CI, and I wrote the generator change and the JSON additions by hand to match each other, without running the generator. So drift is possible. Could you run `npm run vectors:check` on this branch? If it reports drift, a paste of the diff is enough, and I'll commit the corrected files, including `public/specs/did-atp/`. You're also welcome to push the regenerated files to the branch directly.

Disclosure: drafted with AI assistance (Claude). I checked the suite names and results against the CI log.

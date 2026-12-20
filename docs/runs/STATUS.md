# Independent runs and where they stand

One row per clean-room run in this folder that was reported in a public thread. Thread state, and whether anyone
replied after our last post, were measured with the GitHub API at **2026-11-21T12:24:18Z** (`STATUS_20261121.json`,
made by `status_measure.py`). "Taken in" lists only what the other project put in its own files, and says whether that
change is merged there or still proposed. Being listed is not an endorsement. Agreement between two readers is not a
certification.

| Record | Target (spec, version) | Result | Thread | State (2026-11-21) | Reply after our last post | Taken in |
| --- | --- | --- | --- | --- | --- | --- |
| [`x402-delivery-receipt-cold`](x402-delivery-receipt-cold/) | x402 `delivery-receipt` v0.2.1; vectors at `d9027a5` | 14/14; rerun 25/25 | [x402#3758](https://github.com/x402-foundation/x402/issues/3758), [x402#4298](https://github.com/x402-foundation/x402/pull/4298) | issue open; PR open, not merged | #4298: yes (2026-11-18) | **proposed**: 7 negative vectors in #4298, credited in its Appendix B |
| [`x402-lnbtc-cold`](x402-lnbtc-cold/) | x402 `exact` on `lnbtc`, shared vectors (PR #3727 at `63d5640`; #4266 at `dc77b23`) | blind 194/199; reader v2 203/206 | [x402#3727](https://github.com/x402-foundation/x402/pull/3727), [x402#4266](https://github.com/x402-foundation/x402/pull/4266) | both PRs open, not merged | #3727: yes (2026-11-13); #4266: none | **proposed**: #4266 (draft, stacked on #3727) is a follow-up written from our run, as its description says |
| [`x402-http-headers-cold`](x402-http-headers-cold/) | x402 HTTP header vectors (PR #4066 at `c3e23c9`) | blind 16/16 | [x402#4066](https://github.com/x402-foundation/x402/pull/4066) | PR open, not merged | yes (2026-11-18) | **proposed**: five candidate vectors adopted into the PR branch |
| [`work-acceptance-record-cold`](work-acceptance-record-cold/) | work-acceptance-record, profiles 1.2.1–1.4.1 | 57/57 at `bc5a138` | [tsc#4](https://github.com/x402-foundation/tsc/issues/4), [work-acceptance-record#8](https://github.com/maximusrufus/work-acceptance-record/issues/8) | both issues open | tsc#4: yes (2026-11-15); #8: yes (2026-11-15) | **merged** in maximusrufus/work-acceptance-record: implementations table row, vectors 12b–16 and 50 ([`README.md`](https://github.com/maximusrufus/work-acceptance-record/blob/8e00300/README.md)) |
| [`acp-dispute-cold`](acp-dispute-cold/) | ACP Dispute Resolution Extension (SEP #303, PR #316 at `db04871`) | 26 cases; two notes | [ACP#316](https://github.com/agentic-commerce-protocol/agentic-commerce-protocol/pull/316) | PR open, not merged | yes (2026-11-15) | **proposed**: §7.4a requirement 5 credited in the PR branch ([`rfc.dispute_resolution.md`](https://github.com/maximusrufus/agentic-commerce-protocol/blob/4c05598/rfcs/rfc.dispute_resolution.md)) |
| [`ap2-evidence-pack-cold`](ap2-evidence-pack-cold/) | ap2-evidence-pack 1.5.3 (AP2#338) | 26/26 | [AP2#338](https://github.com/google-agentic-commerce/AP2/issues/338) | issue open | yes (2026-10-25) | **merged** in robertolocatelli81-dev/ap2-evidence-pack: README and CHANGELOG ([`README.md`](https://github.com/robertolocatelli81-dev/ap2-evidence-pack/blob/fffadff/README.md)) |
| [`aps-lease-revocation-axes-cold`](aps-lease-revocation-axes-cold/) | APS conformance suite, `lease-revocation-axes` revision 2 | 176/176 | [aps-conformance-suite#186](https://github.com/Agent-Authority-Conformance/aps-conformance-suite/issues/186) | issue closed 2026-10-27 | yes (2026-10-27) | **merged**: interop record, PR #188 merged 2026-10-24 ([`run-report.md`](https://github.com/Agent-Authority-Conformance/aps-conformance-suite/blob/7141c61/interop/aos-catalog-lra-cold-3e882bc/run-report.md)) |
| [`iab-web-bot-auth-cold`](iab-web-bot-auth-cold/) | IAB Web Bot Auth profile (PR #4 at `3bcfb96`) | 91/91; 3 proposed vectors | [iab-agentic-primitives#4](https://github.com/IABTechLab/iab-agentic-primitives/pull/4) | PR open, not merged | none | — |
| [`w3c-atp-did-cold`](w3c-atp-did-cold/) | W3C ATP `did:atp` identifier rules, vectors at `8e4f7ac` | 11/11; 4 proposed additions | [atp#8](https://github.com/w3c-cg/atp/issues/8) | issue open | yes (2026-11-18) | — (additions to go through the CG's contribution process) |
| [`a2c-smcp-conformance-cold`](a2c-smcp-conformance-cold/) | A2C-SMCP conformance vectors at `1a81dee` | blind 81/81 | [a2c-smcp-protocol#78](https://github.com/A2C-SMCP/a2c-smcp-protocol/issues/78) | issue open (ours) | none | — |
| [`agent-custody-receipt-v0.2-cold`](agent-custody-receipt-v0.2-cold/) | agent-custody receipt v0.2, published conformance vectors | 97/97 on the verdict; 4/4 audit | [agent-custody#185](https://github.com/svayatta/agent-custody/issues/185) | issue open | yes (2026-11-02) | — |
| [`agent-did-rfc001-cold`](agent-did-rfc001-cold/) | Agent-DID RFC-001 fixtures at `37a3190` | blind 46/46 | [agent-did#127](https://github.com/edisonduran/agent-did/issues/127) | issue open (ours) | none | — |
| [`openab-computer-conformance-cold`](openab-computer-conformance-cold/) | openab-computer conformance vectors at `8094277` | third reader; see record for per-file results | [openab-computer#24](https://github.com/openabdev/openab-computer/issues/24) | issue closed 2026-11-07 | yes (2026-11-07) | — |
| [`otc-effect-evidence-cold`](otc-effect-evidence-cold/) | autonomous-ot-control federation fixtures v2 | 12/12, 10/10; 21-mutant battery | [autonomous-ot-control#39](https://github.com/darklordVirtual/autonomous-ot-control/pull/39) | PR open, not merged | none | **proposed**: a row for this catalog in the PR |
| [`wasmagent-aep-cold`](wasmagent-aep-cold/) | AEP conformance corpus at `0039ad6` | blind 32/32 | [wasmagent-protocol#261](https://github.com/WasmAgent/wasmagent-protocol/issues/261) | issue closed 2026-11-01 | yes (2026-11-01) | — |
| [`e6-receipt-to-bill-cold`](e6-receipt-to-bill-cold/) | VeritasActa E6 receipt-to-bill fixture v1.1.0 | 12/12 | [agent-governance-vocabulary#177](https://github.com/aeoess/agent-governance-vocabulary/issues/177) | issue open (active) | yes (2026-11-18) | — |
| [`anchor-pointer-evm-log-cold`](anchor-pointer-evm-log-cold/) | giskard09's `evm-log` anchor vectors | 14/14, live RPC | [agent-governance-vocabulary#217](https://github.com/aeoess/agent-governance-vocabulary/issues/217) | issue open | yes (2026-10-29) | — |
| [`wimse-http-signature-cold`](wimse-http-signature-cold/) | IETF WIMSE HTTP signature test vectors (draft-miao-…-00) | 26/26 applicable of 29; 10 proposed vectors | [FG-TIDA/themes#66](https://github.com/FG-TIDA/themes/issues/66) | issue open | not yet posted | — |

**After the measurement (added 2026-11-22, the row above is left as measured):** on agent-did#127, at
2026-11-21T15:34:28Z, the maintainer wrote that everything the run raised "has landed and shipped in `1.0.0-rc.5`" (84 HTTP
verification vectors, RFC-001 text, a real Multikey). The comment names `aos-standard/catalog@38720e6` as "the external
reader behind this work", and the issue was closed as done. So that row now reads **merged** in edisonduran/agent-did,
released in `v1.0.0-rc.5`. The rerun asked for there is in
[`agent-did-rfc001-cold/rerun-rc5-76b4f73/`](agent-did-rfc001-cold/rerun-rc5-76b4f73/).

**Also after the measurement (added 2026-11-23):** agent-did#306 (merged 2026-11-22T19:52:48Z) closed the five gaps of the
rc.5 rerun with eleven vectors, and the rerun on it is in [`agent-did-rfc001-cold/rerun-pr306-d09ca9f/`](agent-did-rfc001-cold/rerun-pr306-d09ca9f/).
The one vector proposed there went in as `accept-url-ipv6-host` in agent-did#307 (merged 2026-11-23T00:37:57Z).
On a2c-smcp-protocol#78, JIAQIA added vectors for the four rules the run found uncovered and closed the issue. They are
merged into `develop` (PR #85, `e811757`) and not yet in the default branch `main`; the SDK re-vendor is a v0.5.1
release gate (#86). So that row now reads **merged to develop**. The rerun on `e811757` is in
[`a2c-smcp-conformance-cold/rerun-e811757/`](a2c-smcp-conformance-cold/rerun-e811757/): 97/97, with all four gaps caught.

**Also after the measurement (added 2026-11-27):** the ACP SEP branch now has an implementations table,
[`CONFORMANCE.md`](https://github.com/maximusrufus/agentic-commerce-protocol/blob/a7bb288105fe37d52e7be124764ef9e40f5aba42/examples/unreleased/dispute_resolution/CONFORMANCE.md).
It lists both of this catalog's cold readers (33 of 33 at `089d8f9`, and 27 of 33 at `db04871`, each marked "no (same
author)") next to Flyingmiata-droid's blind reader, APAF-1 and TruceHQ, and every row was rerun with the branch's runner.
It is **proposed** in PR #316, not merged.

**Also after the measurement (added 2026-11-30):** the did:atp run is cited in a W3C AI KR Community Group draft. UC-05 in
[`trust/trustusecases.md`](https://github.com/w3c-cg/aikr/blob/f8761d560f558369e195705b06684180d7b083a7/trust/trustusecases.md)
says "an independent implementer reproduced 11 of 11" and points to atp#8, without giving a name. In
[aikr#51](https://github.com/w3c-cg/aikr/issues/51), zambodotdev graded that claim "verified" after checking the record and
its pin, not by a re-run. It is a Community Group draft, not a W3C standard, and not an endorsement.

**Year end (added 2026-12-20, measured 2026-12-20T05:48:17Z; the year in one page is [`YEAR_2026.md`](YEAR_2026.md)):**

Changes since the notes above:

- **agent-did:** three more vectors for requests with two Agent-DID signatures were merged in
  [#332](https://github.com/edisonduran/agent-did/pull/332) (`20efb627`, 2026-12-14), from our issue #331.
- **a2c-smcp-protocol:** the vectors of PR #85 (`e811757`) are now in the default branch `main`. That row now reads **merged**.
- **agent-governance-vocabulary#217:** closed as completed on 2026-12-19. Draft 1.2 met 31 of 31 expectations. Adopting
  the form in the vocabulary would be a separate pull request.

Proposed in official specifications and test suites, not merged:

| Pull request | What it takes from a run | State | Why it is not merged |
| --- | --- | --- | --- |
| [x402#4066](https://github.com/x402-foundation/x402/pull/4066) (MajorTal) | five header cases | open, review required, head `f03b91cc` | No maintainer review yet. The author asked for one on 2026-12-15. GitHub Actions checks pass. |
| [x402#4119](https://github.com/x402-foundation/x402/pull/4119) (wyf027) | four `required` arrays | open, review required, head `92bc7b1e` | No review yet. Assigned to a maintainer, last asked on 2026-12-15. GitHub Actions checks pass. |
| [ACP#316](https://github.com/agentic-commerce-protocol/agentic-commerce-protocol/pull/316) (maximusrufus) | §7.4a requirement 5; 33 conformance cases | open, review required, head `a7bb2881` | The SEP (#303) has no sponsor yet, which its process asks for before formal review. A reader also [reported](https://github.com/agentic-commerce-protocol/agentic-commerce-protocol/pull/316#issuecomment-7879018746) on 2026-12-20 that §4.4 compares each receipt's `reference` with `checkout_hash`, while AP2 compares it with the hash of that receipt's own mandate. Our readers followed §4.4 and did not notice this. |
| [MCP conformance#618](https://github.com/modelcontextprotocol/conformance/pull/618) (cig13zs) | the check proposed in our #612 | open, changes requested, head `fea27ea3` | The author answered the review on 2026-12-14. The second review is pending. |
| [x402#4298](https://github.com/x402-foundation/x402/pull/4298) (johnInarti) | seven negative vectors | open, review required, head `d9027a5a` | Stacked on #3783, which is open. The CI workflows have not run. |
| [x402#4266](https://github.com/x402-foundation/x402/pull/4266) (MajorTal) | follow-up to the `lnbtc` run | draft, head `51617802` | The author keeps it as a draft until #3727 lands. |

"Reply after our last post" counts any human comment after our last comment, or after our opening post when the
thread is ours. It does not say the reply was addressed to us. Each row's record has the details.

**Proposed** means the change is in the other project's open PR or branch, and not yet in its default branch.
**Merged** means it is in the default branch of the repository named.

This table does not cover every folder. Records without a thread of their own (PriorSeal runs,
`acceptance-record-cold-27`, the anchor-pointer drafts, `jcs-number-vectors`, `ledger-timestamps`) are left out. The
README's Runs table lists every folder.

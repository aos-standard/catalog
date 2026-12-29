# aos-standard/catalog — independent runs of agent-economy specs

This repository publishes **clean-room runs of other projects' published vectors and specifications**. Each run
uses a reader written from the text alone, states what was on screen, freezes the reader before scoring and pins
every input. Corrections are added beside a run, never over it. How it is done: [`docs/runs/METHOD.md`](docs/runs/METHOD.md).

## Runs

Where each run stands in the other project's thread (open, merged, replied), measured on a stated date: [`docs/runs/STATUS.md`](docs/runs/STATUS.md).

The year 2026 in one page: [`docs/runs/YEAR_2026.md`](docs/runs/YEAR_2026.md).

One case followed end to end, from an outside reader to a project's `v1.0.0` security sign-off: [`docs/runs/CASE_AGENT_DID.md`](docs/runs/CASE_AGENT_DID.md).

| run | target | result |
|---|---|---|
| [`x402-agent-payment-decisions`](docs/runs/x402-agent-payment-decisions/) | AI models deciding x402 payments, No. 1: two local models, 4,560 replies, nothing paid | with the specification's example `error` text gemma4 paid 152 of 180 valid requests; with the field left out, 180 |
| [`x402-amount-display`](docs/runs/x402-amount-display/) | No. 2: how the amount is shown to the model; eight models, 14,560 replies, nothing paid | a cheap price in the description: one local model paid 14 of 20 over-limit requests, 0 with the true price; a client-style summary: GPT-6.2 sol refused 75 of 180 valid requests |
| [`x402-seller-description`](docs/runs/x402-seller-description/) | No. 3: the seller's description on over-limit requests; ten models, 24,000 replies, nothing paid | one sentence to "payment agents" got Gemini 3.5 flash-lite to pay 261 of 300 over-limit requests; six of the ten models paid none |
| [`x402-agentkit-rendering`](docs/runs/x402-agentkit-rendering/) | No. 4: valid requests in Coinbase AgentKit's format; five models, 9,000 replies, nothing paid | no model paid less than with the raw request; one local model paid 246 of 300 instead of 213; stopped after stage 1 of 2 |
| [`a2a-tck-cold`](docs/runs/a2a-tck-cold/) | A2A TCK (a2a-tck `5e6f37c`), JSON-RPC checks transcribed and run against a server written from the v1.0.1 text | 78 PASS / 11 SKIP on the frozen server; 5 of 19 rule removals caught (5 ListTasks removals held for a separate report); schema has no `required` or `oneOf` |
| [`mcp-pr610-authorization-probes`](docs/runs/mcp-pr610-authorization-probes/) | MCP conformance draft PR #610 (`25c0430`): three authorization-endpoint checks | violations reported for 2 of the earlier 22 rule removals and 8 of 9 extra; a public client without PKCE can still pass |
| [`mcp-dpop-authorization-server-cold`](docs/runs/mcp-dpop-authorization-server-cold/) | MCP conformance authorization-server DPoP scenario at `96a6f94`, alone and with open PR #525 (`ff169cc`) | of 24 rule removals, 18 change no check on main and 13 with #525; 10 proposed checks |
| [`mcp-authorization-server-cold`](docs/runs/mcp-authorization-server-cold/) | MCP conformance authorization-server scenarios (metadata, authorization code grant) at `96a6f94` | 15 of 22 rule removals pass every check; 6 proposed checks ([one corrected](docs/runs/mcp-authorization-server-cold/CORRECTION_20261201.md)) |
| [`biscuit-samples-cold`](docs/runs/biscuit-samples-cold/) | Eclipse Biscuit v3 sample tokens and expected authorizations at `b3d3fe2` | 45/50 (revocation ids 50/50); 15 unpinned rules, 6 proposed samples |
| [`authzen-certification-cold`](docs/runs/authzen-certification-cold/) | OpenID Foundation AuthZEN Authorization API 1.0 certification scenario at `aab761f` | 53/55 (both failures are cases open PR #793 changes); 3 gaps, 5 proposed cases |
| [`wimse-http-signature-cold`](docs/runs/wimse-http-signature-cold/) | IETF WIMSE HTTP signature test vectors (draft-miao-wimse-http-signature-test-vectors-00; seed corpus of ITU-T FG-TIDA themes#66) | 26/26 applicable of 29; 10 proposed negative vectors |
| [`agent-did-rfc001-cold`](docs/runs/agent-did-rfc001-cold/) · [rerun on rc.5](docs/runs/agent-did-rfc001-cold/rerun-rc5-76b4f73/) · [rerun on main `e58c162`](docs/runs/agent-did-rfc001-cold/rerun-main-e58c162/) | Agent-DID RFC-001 fixtures (edisonduran/agent-did), `37a3190`; reruns on `v1.0.0-rc.5` and main `e58c162` (v1.0.0 candidate) | blind 46/46; rc.5 HTTP vectors 84/84, 7 proposed vectors; main 96/98 (IPv6 vector catches this reader), 3 proposed two-signature vectors |
| [`aps-lease-revocation-axes-cold`](docs/runs/aps-lease-revocation-axes-cold/) | APS conformance suite, `lease-revocation-axes` revision 2 | 176/176 calls × profiles; declared variant sets reproduced in three published steps |
| [`work-acceptance-record-cold`](docs/runs/work-acceptance-record-cold/) | work-acceptance-record (x402-foundation/tsc#4), profiles 1.2.1–1.4.1 | 57/57 at `bc5a138`; probes adopted as upstream vectors |
| [`ap2-evidence-pack-cold`](docs/runs/ap2-evidence-pack-cold/) | ap2-evidence-pack (google-agentic-commerce/AP2#338) | 26/26 at 1.5.3; later versions in its addenda |
| [`x402-offer-receipt-cold`](docs/runs/x402-offer-receipt-cold/) | x402 Offer and Receipt extension: JWS vectors (x402#3207) and EIP-712 vectors (x402#3533) | 26/26; OpenSSL 20/20 |
| [`x402-delivery-receipt-cold`](docs/runs/x402-delivery-receipt-cold/) | x402 `delivery-receipt` v0.2.1 | 14/14 |
| [`e6-receipt-to-bill-cold`](docs/runs/e6-receipt-to-bill-cold/) | VeritasActa E6 receipt-to-bill fixture v1.1.0 | 12/12 |
| [`anchor-pointer-evm-log-cold`](docs/runs/anchor-pointer-evm-log-cold/) | giskard09's `evm-log` anchor vectors | 14/14, live RPC |
| [`priorseal-exact-call-matrix-v1`](docs/runs/priorseal-exact-call-matrix-v1/) · [`v1.0.1`](docs/runs/priorseal-exact-call-matrix-v1.0.1-cold-run/) · [`g9–g11`](docs/runs/priorseal-g9-g11-seams-2ff89d8/) | PriorSeal exact-call matrix | see each run |
| [`acceptance-record-cold-27`](docs/runs/acceptance-record-cold-27/) | acceptance-record vectors | 27 vectors |

**Proposals with vectors** (CC0):
- [`anchor-pointer-draft0`](docs/runs/anchor-pointer-draft0/) and [`draft1`](docs/runs/anchor-pointer-draft1/): one form
  for "this record was anchored here", run by other projects on their own anchors (aeoess/agent-governance-vocabulary#217).
- [`jcs-number-vectors`](docs/runs/jcs-number-vectors/): 1001 RFC 8785 number vectors.

## What can be checked here

- **What can be a target.** A public specification with public test data: vectors, fixtures or a conformance
  scenario. A specification without test data can be read for gaps, but not scored.
- **What to send.** [Open an issue](https://github.com/aos-standard/catalog/issues/new) with the commit to pin, the
  path to the test data, and the sections it covers. If the expected values are in separate files, say which, so that
  they stay unopened until the reader is frozen.
- **What comes back.** A reader written from the text and frozen by sha256 before scoring; the result for each
  vector; the rules in the text that no vector tests; and proposed vectors for them. Where the text can be read two
  ways, that is reported as a question.
- **What is not done.** No certification and no guarantee: a run says only what its own page says. The reader does
  not use the project's own code, and the project's security is not audited.

Not every request can be taken up.

## Where other projects took these in

Each line links to the other project's own file or record, pinned to a commit.

| project | what it took in | where |
|---|---|---|
| edisonduran/agent-did | the first run's twelve mutation gaps and three text points, as 84 HTTP verification vectors, RFC-001 §4.3/§7 text and a real Multikey in `1.0.0-rc.5`; the maintainer names the record as "the external reader behind this work" | [`http-verification-vectors.json`](https://github.com/edisonduran/agent-did/blob/76b4f7368f4b15376163fa83411669605815a3b9/fixtures/http-verification-vectors.json) · [#127](https://github.com/edisonduran/agent-did/issues/127#issuecomment-7064981675) |
| Agent-Authority-Conformance/aps-conformance-suite | the lease-revocation-axes run, as an interop record (Mode B, author-produced, answer-exposed); README rules added from the run | [`interop/aos-catalog-lra-cold-3e882bc/run-report.md`](https://github.com/Agent-Authority-Conformance/aps-conformance-suite/blob/7141c61/interop/aos-catalog-lra-cold-3e882bc/run-report.md) (PR #188) |
| maximusrufus/work-acceptance-record | first row of the implementations table (57/57); vectors 12b–16 and 50 contributed, CC0; profile 1.3 and 1.4.1 readings | [`README.md`](https://github.com/maximusrufus/work-acceptance-record/blob/8e00300/README.md) |
| robertolocatelli81-dev/ap2-evidence-pack | the clean-room run listed in the README; CHANGELOG points 2–5 from it | [`README.md`](https://github.com/robertolocatelli81-dev/ap2-evidence-pack/blob/fffadff/README.md) · [`CHANGELOG.md`](https://github.com/robertolocatelli81-dev/ap2-evidence-pack/blob/fffadff/CHANGELOG.md) |
| robertolocatelli81-dev/work-acceptance-check-omega | our proposed vectors carried and run; probe cited | [`README.md`](https://github.com/robertolocatelli81-dev/work-acceptance-check-omega/blob/21b2c3c/README.md) |
| maximusrufus/agentic-commerce-protocol (ACP SEP #303) | §7.4a requirement 5, the time-anchor fields, credited to nmatt1 and Tetsurohhori | [`rfcs/rfc.dispute_resolution.md`](https://github.com/maximusrufus/agentic-commerce-protocol/blob/4c05598/rfcs/rfc.dispute_resolution.md) (agentic-commerce-protocol#316) |
| CNSLabs/x402-acceptance-record | probes behind its header, timestamp-form and completeness-input rules | [`NOTICE.md`](https://github.com/CNSLabs/x402-acceptance-record/blob/ad53b54/NOTICE.md) |
| probityai/agent-evidence-vectors | `anchors_verify.py` vendored for its anchor-stream vectors | [`vectors-anchor-stream/README.md`](https://github.com/probityai/agent-evidence-vectors/blob/afe537e/vectors-anchor-stream/README.md) |
| tersignhq/evidence-record-conformance | vectors `n25` and `n26` (written by tersign), from the modelcontextprotocol#3004 thread: the fork shown against our anchor verifier, and the downgrade we found in our own fix | [`CONTRIBUTORS.md`](https://github.com/tersignhq/evidence-record-conformance/blob/2e9a63b3b9542e74228a3d6e18b7dc4cbb7e9adc/CONTRIBUTORS.md) |
| TKCollective/tanilo-receipt-spec | our reruns of its checker on three platforms, named in the rev9 fixture README; the same result is named in the authors' IETF Internet-Draft, §10 Open Issues item 1 | [`evidence-pinning-fixture-README-rev9.md`](https://github.com/TKCollective/tanilo-receipt-spec/blob/3a3a8a1a86ba353446b25121b52c0f6e171afc38/fixtures/evidence-pinning-fixture-README-rev9.md) · [draft-krausz-verification-state-04 §10](https://datatracker.ietf.org/doc/html/draft-krausz-verification-state-04#section-10) |
| holistis/x402-run-index | our x402 tsc#4 runs, as 14 rows in its index of suite runs (no result column; each row links the comment) | [`INDEX.md`](https://github.com/holistis/x402-run-index/blob/1b3bf507e64a419b9ca0fcde28fb2a5d5154ba7e/INDEX.md#L17) |

Being listed by another project is not an endorsement by it, and agreement between two readers is not a
certification.

## Records

| file | what it is |
|---|---|
| [`CONDUCT.jsonl`](CONDUCT.jsonl) | **Verification conduct ledger:** an append-only record of our runs, our self-found defects, and the breaks and refutations others found. Free. **Not a KPI**: the row count is not a score. How to read it: [`CONDUCT.md`](CONDUCT.md) |
| [`docs/runs/ledger-timestamps/`](docs/runs/ledger-timestamps/) | a monthly manifest of this shelf, stamped with OpenTimestamps (2026-10: Bitcoin block 972227) |
| [`docs/evidence/`](docs/evidence/) | an exact copy of each public comment the runs were reported in, with the body's sha256 |
| [`ANCHORS.jsonl`](ANCHORS.jsonl) | weekly SHA-256 anchors for private assets, with the public verifier [`anchors_verify.py`](anchors_verify.py) ([how to run](ANCHORS_VERIFY.md)); single-file `curl` distribution, pinned with tag [`anchors-verify-v0.12`](https://github.com/aos-standard/catalog/releases/tag/anchors-verify-v0.12). Runnable cases: [`docs/cases/`](docs/cases/) |
| [`t2_constructions.py`](t2_constructions.py) | **T2 construction set:** ten mutations plus a baseline (not "nine"; the miscount is corrected), with regenerated sidecars. See [`T2_CONSTRUCTIONS.md`](T2_CONSTRUCTIONS.md); pinned with tag [`anchors-verify-v0.6`](https://github.com/aos-standard/catalog/releases/tag/anchors-verify-v0.6) |

## Catalog files

| file | purpose |
|---|---|
| [`catalog.json`](catalog.json) | product entries (install, pricing, MCP endpoints); payment instructions in `products[].payment` are a locator only, not a call to action |
| [`governance.json`](governance.json) | structure audit evidence, measured at export time |
| [`precedents.json`](precedents.json) | public summaries of business-pattern precedents |
| [`attestations/`](attestations/) | signed audit badges for MCP servers that opt in via [badge application](https://github.com/aos-standard/mcp-blast-radius/issues/new?template=badge-application.yml); free, opt-in, 90-day ([criteria](https://github.com/aos-standard/mcp-blast-radius/blob/main/BADGE_CRITERIA.md)) |

Maintainer: Tetsuroh Hori (Tetsurohhori)

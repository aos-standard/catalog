# What agent-protocol test suites don't check: one-rule mutants against thirteen published test sets

*Tetsuroh Hori ([@Tetsurohhori](https://github.com/Tetsurohhori)) — written as an individual.*

Since September I have been writing small readers for agent-protocol specifications from the text alone, freezing
them, and scoring them once against the project's own published vectors or conformance scenario. Then I take the
frozen reader apart one rule at a time and rerun the same tests, to see which rules no test notices.

Thirteen of these runs are public, each pinned to a commit: x402 (three sets), ACP, MCP's conformance suite (three
records), Agent-DID, the OpenID AuthZEN certification scenario, did:atp, Eclipse Biscuit, the WIMSE HTTP signature
vectors and the IAB Web Bot Auth profile. This post is about what kept coming back across them. Four kinds of gap
showed up in more than one project, written by different people for different protocols.

None of this is a conformance result. Agreement between my reader and a test set means two readings of a text agree;
it certifies nothing. Where my own reader was wrong, I say so below.

## The method, in one paragraph

A reader is written from the specification and the vector file's input layout, without opening any implementation.
Expected values are sealed before the reader is frozen; the freeze file records hashes and what had been read. For
later runs, a prediction is written before scoring. The reader is then scored once. After that, a mutant script
removes or changes one rule of the frozen reader at a time and reruns the same tests; a mutant that every test still
passes marks a rule the test set does not pin. Other projects' code is not run. Each record's `FREEZE.txt` (or
equivalent) says what was seen when, and runs that saw expected values first are labelled answer-exposed.
([METHOD.md](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/METHOD.md))

## What was measured

| Test set (pinned) | First scored result | Record |
| --- | --- | --- |
| x402 HTTP header vectors, PR #4066 at `c3e23c9` | 16/16 | [x402-http-headers-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/x402-http-headers-cold/README.md) |
| x402 `exact` on `lnbtc`, PR #3727 at `63d5640` | 194/199; 26 of 36 mutants caught | [x402-lnbtc-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/x402-lnbtc-cold/README.md) |
| x402 `delivery-receipt` v0.2.1, PR #3783 | 12/14 (answer-exposed) | [x402-delivery-receipt-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/x402-delivery-receipt-cold/RUN.md) |
| ACP dispute resolution, SEP #303 / PR #316 at `db04871` | 26 cases; two notes on the example | [acp-dispute-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/acp-dispute-cold/README.md) |
| MCP conformance, authorization-server scenarios at `96a6f94` | 7 of 22 mutants caught | [mcp-authorization-server-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/mcp-authorization-server-cold/README.md) |
| MCP conformance, DPoP scenario at `96a6f94` (and #525) | all checks pass | [mcp-dpop-authorization-server-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/mcp-dpop-authorization-server-cold/README.md) |
| MCP conformance #610 (three proposed checks) | run against 31 rule removals | [mcp-pr610-authorization-probes](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/mcp-pr610-authorization-probes/README.md) |
| Agent-DID RFC-001 fixtures at `37a3190`, rerun on `e58c162` | 46/46; 12 rules unpinned; rerun 96/98 | [agent-did-rfc001-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/agent-did-rfc001-cold/README.md) |
| AuthZEN Authorization API 1.0 certification scenario at `aab761f` | 53/55; 7 of 21 mutants caught | [authzen-certification-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/authzen-certification-cold/README.md) |
| did:atp identifier rules, `w3c-cg/atp` `8e4f7ac` | 11/11 (identifiers only) | [w3c-atp-did-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/w3c-atp-did-cold/README.md) |
| Eclipse Biscuit samples at `b3d3fe2` | 45/50; revocation ids 50/50 | [biscuit-samples-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/biscuit-samples-cold/README.md) |
| WIMSE HTTP signature test vectors (draft-miao -00) | 29 judged vectors | [wimse-http-signature-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/wimse-http-signature-cold/README.md) |
| IAB Web Bot Auth, PR #4 at `3bcfb96` | 91/91 | [iab-web-bot-auth-cold](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/iab-web-bot-auth-cold/README.md) |

The two AuthZEN failures are cases that PR #793 later changed; it was merged on 2026-11-27, and the scenario moved
on after `aab761f`. Everything below about AuthZEN is about that version. The three AuthZEN cases quoted in this post
read the same at `8144cbd` (2026-12-07).

## Gap 1: the suite checks that a correct implementation passes, not that a wrong one fails

This was the most common pattern in these runs. A test set made of valid requests, or of one valid flow, shows that a correct
implementation gets through. It says little about which rules an implementation actually enforces.

- **MCP authorization server.** Of 22 one-rule removals, 7 were caught. The other 15 passed every check, including a
  `code_verifier` that is never compared with the challenge, a code that can be redeemed twice, `redirect_uri`
  matched by prefix, and a wrong `client_secret` accepted. The scenario description itself lists only success-path
  requirements. Negative checks for the code grant are proposed upstream in the issue
  [conformance#578](https://github.com/modelcontextprotocol/conformance/issues/578) and the pull request
  [#610](https://github.com/modelcontextprotocol/conformance/pull/610).
- **AuthZEN.** Of 21 mutants, 7 were caught. Some survivors are out of scope by design; three groups are not (Gap 3).
- **Agent-DID.** The first run agreed on all 46 fixture values, and then 12 rules turned out to be pinned by no vector:
  for example `now <= expires`, a required `nonce`, and refusing a repeated `(keyid, nonce)`. The maintainer turned
  these into HTTP verification vectors in `1.0.0-rc.5`
  ([fixture at `76b4f73`](https://github.com/edisonduran/agent-did/blob/76b4f7368f4b15376163fa83411669605815a3b9/fixtures/http-verification-vectors.json)).
- **x402 `lnbtc`.** 26 of 36 mutants were caught; three more survive because, on these inputs, another check gives
  the same outcome.

A perfect score on a suite like this is weak evidence. The mutant count is the more useful number.

## Gap 2: the verdict is checked, the reason is not

Many test sets check whether a request is accepted or rejected, but not which rule rejected it. Two implementations
that reject for different reasons look identical to the suite and diverge as soon as a caller acts on the error.

- **x402 header vectors.** Cases compare the decoded JSON; reasons are not compared (the record's scorer follows the
  vectors README in this).
- **x402 `lnbtc`.** Two of the seven disagreements differ only in the reason. In one, the text lists binding failures
  under no local reason. In the other, the expected reason follows from reading "strictly decode" as including zero
  padding, and the text does not list what strict decoding includes.
- **Agent-DID, two signatures.** The v1.0.0 candidate allows a second, non-Agent-DID signature next to the Agent-DID
  one ([#325](https://github.com/edisonduran/agent-did/pull/325)). When a request carries two signatures and one is
  bad, which reason should a verifier report? Three rules here are untested; I proposed vectors in
  [agent-did#331](https://github.com/edisonduran/agent-did/issues/331), and the maintainer has opened
  [#332](https://github.com/edisonduran/agent-did/pull/332) with three vectors of its own (open, as of writing).

## Gap 3: the rule lives outside the normative text

Sometimes the rule a reader needs is not in the specification at all. It is in the vector README, or in the
description of a test, and the two do not always say the same thing.

- **x402 header vectors.** The only place that names the base64 variant (RFC 4648 §4, with §3.3's rejection of
  characters outside the alphabet) is the vectors README, written together with the cases. A reader from the
  transport spec alone sees "base64-encoded".
- **AuthZEN.** Test `c-2-2-4` says the deny "is based on `properties.status` being `"archived"`, not on the resource
  identifier". But it sends `record-2`, whose fixture status is already `archived`, so a PDP that ignores request
  properties, or decides by identifier, passes. Test `c-3-2-7` says it validates "whole-object override", but its
  overriding `resource` carries every field, so a PDP that merges sub-fields gets the same result. In both, the
  description promises more than the request can distinguish.
- **ACP dispute resolution** (a draft, unmerged). §4.5 marks `factors` Required and §12 says the five names are
  fixed, but the schema has no `required` inside `factors`, so the published example validates with three of five.

## Gap 4: the bytes at the edges are never reached

Signature bases and canonical forms are where implementations quietly differ: IPv6 brackets in `@authority`, an
explicit default port, an empty query, JSON with duplicate member names, whitespace at the ends of a header value.
If no vector passes through an edge, the suite cannot see which way an implementation went.

- **Agent-DID, first run.** `@query` with no query, a default port, re-serializing `@signature-params`, and duplicate
  names in JCS input were not reached by any vector.
- **x402 header vectors.** Trimming spaces and tabs from the ends of the value survives as a mutant. HTTP strips that
  whitespace before a decoder sees it (RFC 9110 §5.5), so the case that looks like it tests a space cannot.

## My own reader was wrong, and a vector caught it

On the Agent-DID v1.0.0 candidate (`e58c162`), my frozen reader failed `accept-url-ipv6-host`. It built `@authority`
from Python's `urlsplit().hostname`, which drops the brackets of an IPv6 literal, so it signed over `2001:db8::1` where
RFC 9421 §2.2.3 gives `[2001:db8::1]`. An earlier rerun of mine had reported this defect and proposed that vector; the
maintainer added it in [#307](https://github.com/edisonduran/agent-did/pull/307). My prediction for this run still
marked it as uncertain, and I missed what my own record said. The corrected reader is kept as a separate, post-hoc
file. ([rerun record](https://github.com/aos-standard/catalog/blob/b605e1c/docs/runs/agent-did-rfc001-cold/rerun-main-e58c162/README.md))

This is Gap 4 from the other side. The edge was real, my reader was on the wrong side of it, and only a vector that
reaches it could show that. Self-found defects like this one go into an append-only
[conduct ledger](https://github.com/aos-standard/catalog/blob/b605e1c/CONDUCT.jsonl) alongside the runs.

## What happened next

Some of this has been taken in by the projects themselves, and some is still proposed. The table of what other
projects took in, with each line pinned to their file, is in the
[catalog README](https://github.com/aos-standard/catalog/blob/b605e1c/README.md#where-other-projects-took-these-in). Being
listed there is not an endorsement by them.

Still open, as of writing: x402 [#4066](https://github.com/x402-foundation/x402/pull/4066) and
[#4119](https://github.com/x402-foundation/x402/pull/4119), ACP
[#316](https://github.com/agentic-commerce-protocol/agentic-commerce-protocol/pull/316), MCP conformance
[#618](https://github.com/modelcontextprotocol/conformance/pull/618) and
[#626](https://github.com/modelcontextprotocol/conformance/issues/626), and agent-did
[#331](https://github.com/edisonduran/agent-did/issues/331) /
[#332](https://github.com/edisonduran/agent-did/pull/332).

Elsewhere: the Internet-Draft
[draft-krausz-verification-state-04](https://datatracker.ietf.org/doc/html/draft-krausz-verification-state-04#section-10)
records one of these reruns in §10; the W3C AIKR Community Group's trust use case UC-05 lists the did:atp result
([`w3c-cg/aikr` `f8761d5`](https://github.com/w3c-cg/aikr/blob/f8761d5/trust/trustusecases.md)); and Agent-DID's
[v1.0 release criteria](https://github.com/edisonduran/agent-did/blob/ccae11192f1d369251671b2ccf2f44a8dda4f64a/docs/RELEASE-1.0-CRITERIA.md) record my
review of RFC-001 §8.

## If you maintain a test set

1. Run your suite against your own reference with one rule removed at a time. Each survivor is either out of scope
   (say so in the README) or a missing case.
2. Put the expected reason in the vector, and compare it.
3. If a rule exists only in the vector README or a test description, move it into the normative text, or say in the
   README that it is not normative.
4. Add one vector per byte-level edge your signature base or canonical form has.

## Limits

One reader per test set, written by one person. A reader that agrees with a suite may share its blind spots. Answer
exposure differs from run to run and is stated in each record. Versions move: every claim here is about the pinned
commit in its record, not about the current state of any project.

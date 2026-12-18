# UCP checkout: a Business written from the specification, scored against the conformance suite's checkout tests

A cold run of the Universal Commerce Protocol (UCP) conformance suite, checkout capability. Run on 2026-12-18 (UTC).

- **Specification:** `Universal-Commerce-Protocol/ucp` at `85acc4d`.
- **Suite:** `Universal-Commerce-Protocol/conformance` at `71c6aef`.
- **Files:** pins and digests are in `PINS.txt`. The companion cart run is `../ucp-cart-cold/`.

None of this is a conformance result. It measures the suite's 35 checkout tests against one reading of the specification, my own.

## Method

1. `reader/ucp_checkout_business_v1.py` is an in-process UCP Business for the Checkout capability over the REST binding, built on the frozen cart reader (`reader/ucp_cart_business_v1.py`, unchanged). I wrote it from the specification text and schemas. It does not offer the fulfillment, discount, AP2 or buyer consent extensions, or Actions. The checkout page allows that: "Fulfillment is optional in the checkout object. This is done to enable a platform to perform checkout for digital goods without needing to furnish fulfillment details."
2. The reader was frozen (`FREEZE.txt`, 2026-12-18T13:42:20Z) after a check against the specification's own examples and MUST rules (`selfcheck/spec_examples.py`, 22/22). `FREEZE.txt` also lists what of the suite I had already read during the cart run (the framework, `shopping/base.py`, the cart tests, the fixtures). No checkout test was read before the freeze.
3. I read the 35 checkout tests and wrote a prediction (`PREDICTION.txt`). It has one arithmetic correction, made before anything was transcribed or run.
4. I transcribed the tests and the helpers they use into `harness/run_checkout_tests.py`, without running the suite's code.
5. I scored the frozen reader once under each of two configurations.
6. I ran 33 one-rule mutants of the reader (`harness/mutants.py`) through the same tests. Each mutant was first checked to change at least one response on probes of my own (`harness/liveness.py`, 33/33 live).

## Scores

| Configuration | PASS | FAIL | SKIP |
| --- | ---: | ---: | ---: |
| Suite defaults (`UCP-Agent` profile `http://localhost:8285/profiles/agent.json`) | 1 | 31 | 3 |
| `--agent_profile_url https://platform.example/profiles/agent.json` | 9 | 22 | 4 |

The prediction was 1 / 31 / 3 and 9 / 22 / 4, test by test.

**Suite defaults.** As in the cart run: every request that names the default `http` agent profile gets `400 invalid_profile_url`, because the reader follows Overview, Fetching, rule 1 ("Implementations **MUST** reject URLs not served over HTTPS"). Only the discovery test passes. Reported as conformance#213.

**With an HTTPS agent profile URL.**

- **21 of the 22 failures happen before the test checks anything.** `create_checkout_session()` (`shopping/base.py`) calls `ensure_fulfillment_ready()` whenever `select_fulfillment` is true, which is the default. That helper reads `checkout["fulfillment"]["methods"][0]` without checking whether the server advertises `dev.ucp.shopping.fulfillment`. A Business without the extension returns no `fulfillment`, so the helper raises `KeyError`. That is all 13 lifecycle tests, three of the four idempotency tests, the eligibility test and four of the five totals tests.
  - `credential_response_test.py` already gates the same call: `if self.server_profile is None or self.server_profile.supports_capability("dev.ucp.shopping.fulfillment")`. The other callers don't.
  - `complete_checkout_session()` calls the helper unconditionally too.
- **The 22nd is a defect in the reader.** `test_checkout_responses_do_not_echo_credentials` catches it returning the Complete request's payment instrument with its `credential`. The overview says Businesses MUST NOT echo credentials. I had not read that section before the freeze.
- **Skips:**
  - buyer consent (2 tests) and discount (1), whose capabilities the reader does not offer;
  - the escalation test, because this Business never returns `requires_escalation` on the path it drives.

## One-rule mutants

| Run | Caught | Survived |
| --- | ---: | ---: |
| The suite, HTTPS configuration | 10 of 33 | 23 |
| Variant: `ensure_fulfillment_ready` gated on the capability, as in `credential_response_test` | 20 of 33 | 13 |
| Variant: conformance PR #212 (head `48c61cf`) transcribed | 20 of 33 | 13 |

The variants are not the suite. I added it after the score (`--gate_fulfillment 1`, `runs/variant_gated_https.json`) to see what the 21 blocked tests check once they can run. Under it the reader scores 29 PASS / 2 FAIL / 4 SKIP. The two failures are the credential echo and `test_update_checkout`, which tests fulfillment itself and would need its own capability gate.

**PR #212.** The second variant transcribes the changes PR #212 (`48c61cf`, base `71c6aef`, the same commit as the score) makes to `shopping/base.py`, `credential_response_test.py` and `lifecycle_test.py` (`--pr212 1`, `runs/variant_pr212_https.json`, `runs/mutants_pr212_summary.txt`). Under it the reader scores 30 PASS / 1 FAIL / 4 SKIP. The one failure is the credential echo. `test_update_checkout` now runs its line-item and buyer checks and passes. It catches the same 20 mutants as the simple gate; `update_drops_buyer` is now caught by `test_update_checkout` as well. Under the suite defaults (`http` profile) the variant still scores 1 / 31 / 3 (`runs/variant_pr212_default.json`), because of the profile URL, not fulfillment.

Caught only under the variant (10):

- `cancel_does_not_cancel`, `cancel_completed_allowed`, `complete_canceled_places_order`, `update_canceled_applies`;
- `completed_mutable`, `completed_without_order`, `second_complete_new_order`;
- `negative_fee`, `two_subtotal_entries`, `unrecognized_claim_blocks`.

Survives both (13), grouped by the rule the mutant breaks:

- **Cart-to-checkout conversion:** `cart_id` without the Cart capability falls back to inline `line_items`; inline `line_items` win over the cart; a second conversion creates a second checkout. No checkout test sends `cart_id`. The cart suite's three conversion tests do, and they were not part of this run.
- **Escalation:** `continue_url` missing, or no `requires_buyer_*` message, on `requires_escalation`. The only escalation test skips unless the Business escalates on its path, and the suite's fixture triggers (`DynamicFixtureContext.TRIGGERS`) include none for escalation.
- **`continue_url` over `http`:** checked only inside the escalation test.
- **Accepted completion:** an `order` during `complete_in_progress`, and an Update applied during it. No test makes completion asynchronous.
- **Create:** a create with neither `line_items` nor `cart_id` accepted; a resource returned when no line can be created.
- **Response capabilities:** a checkout response listing `dev.ucp.shopping.cart`.
- **Line totals:** a line total that ignores `quantity`. The totals test uses quantity 1 and says so (`partly`).
- **Eligibility:** completing with an accepted claim that was never verified.

Files: `README.md`, `FREEZE.txt`, `PREDICTION.txt`, `PINS.txt`, `reader/`, `selfcheck/`, `harness/`, `runs/`, `SHA256SUMS`. The specification and suite are not copied here; `PINS.txt` gives their commits and the digests of the files read.

Reproduce, from this directory, with the suite checked out at `71c6aef` next to it as `conformance/`:
`python3 -I -B harness/run_checkout_tests.py reader conformance/shopping/fixtures/flower_shop out.json --agent_profile_url https://platform.example/profiles/agent.json`
(add `--suite_dir <path>` if the suite checkout is elsewhere; the harness reads `shopping-agent-test.json` from it).

Disclosure: assisted by AI (Claude). I wrote and froze the reader, ran everything myself, and remain responsible for what is claimed here.

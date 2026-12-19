# Re-measurement on conformance main `5d9e214`

Run on 2026-12-19. Same frozen reader and same 33 one-rule mutants as the parent record, against the conformance suite after PR #190 was merged, with PR #212 (open, head `4cd70cb`) transcribed. It is a re-measurement, not a new score: I knew the 2026-12-18 results. The prediction (`PREDICTION.txt`) was written after reading the tests and before running anything.

This run also covers two files the parent record left out: `shopping/validation/validation_test.py` and the cart tests, which hold the suite's only cart-to-checkout conversion tests. Like the parent, it is not a conformance result, and none of the suite's code was run.

## Results

HTTPS agent profile, PR #212 transcribed:

| Tests | PASS | FAIL | SKIP | Predicted |
| --- | ---: | ---: | ---: | --- |
| `shopping/checkout` (38) | 31 | 1 | 6 | 31 / 1 / 6 |
| `shopping/validation/validation_test.py` (10) | 5 | 2 | 3 | 6 / 1 / 3 |
| cart tests, and the cart and checkout cases of `json_bodies_test.py` (9) | 6 | 0 | 3 | 6 / 0 / 3 |

The 35 tests of the parent record have the same outcomes as before. Without PR #212 (`runs/main190_https.json`) the first row is 9 / 25 / 4 and the second 4 / 3 / 3. With the suite's default `http` profile URL (`runs/main190_default.json`) they are 1 / 34 / 3 and 0 / 7 / 3.

The three failures:

- **`test_checkout_responses_do_not_echo_credentials`**: the reader's own defect, as before.
- **`test_payment_failure`**: the test sends the fixture token `fail_token` and expects a refusal. The reader knows nothing of that token and places the order. This is a limit of the reader's setup, not a finding about the suite.
- **`test_update_inventory_validation`**: not predicted. The test asks for 10001 units of an item with 1000 in stock. The reader answers as the specification's REST example does: it returns the quantity reduced to 1000 and a `quantity_adjusted` warning at `$.line_items[0].quantity`. The test accepts that answer only if the response has no message of type `error` at all. It creates the checkout without a buyer, so this Business also reports a recoverable `missing` error at `$.buyer.email`, which has nothing to do with stock. The test then looks for a stock error and fails. With a buyer on the checkout the same update gives only the warning (`probe_not_in_suite` in the result file, my own probe). `test_quantity_revision_is_explained`, new in #190, judges the same update and passes.

## One-rule mutants

23 of 33 caught, as predicted (20 in the parent record's PR #212 variant). Newly caught:

- `continue_url_http`, by `test_continue_url_is_absolute_https_url`, new in #190;
- `cart_not_authoritative` and `conversion_not_idempotent`, by the cart suite's conversion tests. Those tests are not new; the parent record did not run them.

Ten survive:

| Mutant | Rule it breaks | Why no test sees it |
| --- | --- | --- |
| `escalation_no_continue_url` | `continue_url` MUST be provided on `requires_escalation` | The escalation test skips unless the Business escalates on its path; no fixture trigger asks for one |
| `escalation_no_buyer_message` | `requires_escalation` MUST carry a `requires_buyer_*` message | Same |
| `in_progress_with_order` | `complete_in_progress` MUST NOT contain `order` | This Business completes synchronously here; no trigger asks for an asynchronous completion |
| `update_in_progress_applies` | An Update during `complete_in_progress` MUST leave the checkout unchanged | Same |
| `unverified_claim_completes` | MUST NOT complete with unresolved eligibility claims | The eligibility test uses an unrecognized claim only |
| `cart_id_falls_back_inline` | `cart_id` without Cart negotiated MUST be rejected | The suite's agent profile always advertises Cart |
| `neither_source_accepted` | A create with neither `line_items` nor `cart_id` MUST be rejected | No test sends one |
| `caps_include_cart` | A checkout response's `ucp.capabilities` MUST NOT include Cart | No test reads `ucp.capabilities` of a checkout response |
| `line_total_ignores_quantity` | A line total MUST be price x quantity | The only line-total check uses quantity 1; the update to quantity 2 checks the checkout's totals, not the line's |
| `all_unavailable_returns_resource` | When no checkout can be created, the response carries no resource | The out-of-stock tests accept a checkout with an error message as well |

The first five need a Business that escalates, completes asynchronously or recognizes a claim. That this reader does not do so on the suite's path is part of why they survive; a Business that does could be checked by the existing escalation test. The other five can be seen from outside on any Business that offers the capabilities involved.

The survivors are measured on the tests listed above. For the rest of the suite I searched the test files at `5d9e214` for these situations and found none; I did not run those files.

## Files

`PREDICTION.txt`, `PINS.txt` (digests of the suite files read), `harness/run_main190.py` (adds to `../harness/`, which is unchanged), `runs/`. The JSONPath check covers only the singular paths this reader emits.

Reproduce, from the parent directory, with the suite checked out at `5d9e214` as `conformance/`:

`python3 -I -B remeasure-5d9e214/harness/run_main190.py reader conformance/shopping/fixtures/flower_shop out.json --agent_profile_url https://platform.example/profiles/agent.json --suite_dir conformance --cart_harness_dir ../ucp-cart-cold/harness --pr212 1 --all_mutants 1`

Disclosure: assisted by AI (Claude). I ran everything myself and remain responsible for what is claimed here.

---
url: https://github.com/Universal-Commerce-Protocol/conformance/pull/212#issuecomment-7843583556
api: https://api.github.com/repos/Universal-Commerce-Protocol/conformance/issues/comments/7843583556
created_at: 2026-12-18T14:36:17Z
fetched_at: 2026-12-18T14:36:30Z
body_sha256: 26f5c08b471a8c42eef13d4fd29d31e670f404c50bb2fc6c145e384b63470abb
note: conformance PR #212 support: 9->30 PASS, mutants 10->20 (71c6aef + PR)
---
An independent measurement of what this PR restores, from a Business that doesn't advertise fulfillment.

I wrote a Business for the Checkout capability from the specification text (checkout and cart, no extensions) and froze it before reading any checkout test. Then I transcribed the 35 tests in `shopping/checkout/` at `71c6aef`, this PR's base, without running the suite's code. I scored the Business once, then reran with this PR's changes to `shopping/base.py`, `credential_response_test.py` and `lifecycle_test.py` transcribed. Its own diff is the same at `48c61cf` and `4cd70cb`. All runs use an HTTPS agent profile URL (see #213). Record: [`ucp-checkout-cold/`](https://github.com/aos-standard/catalog/tree/c220be0/docs/runs/ucp-checkout-cold).

| | PASS | FAIL | SKIP |
| --- | ---: | ---: | ---: |
| `71c6aef` | 9 | 22 | 4 |
| `71c6aef` + this PR | 30 | 1 | 4 |

- On `71c6aef`, 21 of the 22 failures are the `KeyError: 'fulfillment'` from #195: all 13 lifecycle tests, three idempotency tests, the eligibility test and four totals tests. With the PR, all 21 run and pass, and `test_update_checkout` checks the line items and buyer.
- The remaining failure is a real defect in my Business, which `test_checkout_responses_do_not_echo_credentials` catches before and after: it echoed the payment credential.

To see what the restored tests check, I ran 33 one-rule mutants of the Business, each first shown to change at least one response. The suite catches 10 of them on `71c6aef` and 20 with this PR. The ten it gains:

- cancel leaves the checkout as it was;
- cancel of a completed checkout succeeds;
- Complete on a canceled checkout places an order;
- Update is applied to a canceled checkout;
- Update is applied to a completed checkout;
- a completed checkout carries no `order`;
- a second Complete places a second order;
- a negative `fee` entry in totals;
- two `subtotal` entries;
- an unrecognized eligibility claim blocks completion.

These numbers are for `71c6aef` plus this PR. They don't cover the tests #190 has since added on `main`.

Disclosure: assisted by AI (Claude). I wrote and froze the Business, ran everything myself, and remain responsible for what is claimed here.

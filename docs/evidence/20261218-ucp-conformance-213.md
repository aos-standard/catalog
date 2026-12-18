---
url: https://github.com/Universal-Commerce-Protocol/conformance/issues/213
api: https://api.github.com/repos/Universal-Commerce-Protocol/conformance/issues/213
created_at: 2026-12-18T13:27:31Z
fetched_at: 2026-12-18T13:29:16Z
body_sha256: 142d21824cd1f2513c7b98bff5c1b121c39c635088fa9d17fe6cc02231a48597
note: UCP cart cold run: http default profile URL
---
### Describe the bug

The suite's default agent profile URL is `http://localhost:8285/profiles/agent.json` (`agent_profile_url()` in `framework/base_test.py`). The specification asks a Business to refuse it. Overview, Profile Requirements, Fetching, rule 1: "Implementations **MUST** reject URLs not served over HTTPS." Rule 7's loopback exception concerns special-use addresses, not the scheme.

So with the defaults, a Business that applies rule 1 answers `400 invalid_profile_url` to every request that carries the suite's `UCP-Agent`. Every cart test that creates a cart then fails before it checks anything. I measured the cart tests only, but any test whose request carries that header would meet the same refusal. The README's options table says to give `--agent_profile_url` "a public URL that reaches it", and the config example uses an `https` tunnel. But nothing says that the default will fail a Business that follows rule 1. The local-development path runs with the default.

### To Reproduce

On `main` at `71c6aef`, with a Business written from the specification text that refuses non-HTTPS profile URLs:

- default flags: of the eight tests that touch the cart (`shopping/cart/cart_test.py` and `test_cart_refusal_body_is_json`), 4 fail with `400 invalid_profile_url`, 3 skip, and only the JSON-body test passes;
- with `--agent_profile_url https://…`: the cancel test passes too, and the three remaining failures are the cart-to-checkout conversion tests, because that Business implements Cart only.

I transcribed the tests and ran them in-process rather than running the suite itself. Record: https://github.com/aos-standard/catalog/tree/2cc1310/docs/runs/ucp-cart-cold

### Expected behavior

One of these would do:

- serve the agent profile over HTTPS by default;
- report a `400 invalid_profile_url` on an `http` profile URL as a configuration problem rather than a test failure;
- say in the README that the default needs a Business that accepts `http` profile URLs, which rule 1 forbids.

Separately, the three conversion tests are gated on the cart capability only. `test_cart_discount_codes_carry_forward_to_checkout` checks the server profile for both cart and checkout; these three don't, so a cart-only Business fails them instead of skipping.

Disclosure: assisted by AI (Claude). I wrote the Business and the transcription and ran them myself, and I am responsible for what is claimed here.

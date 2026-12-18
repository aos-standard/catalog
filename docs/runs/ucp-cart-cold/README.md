# UCP cart: a Business written from the specification, scored against the conformance suite's cart tests

A cold run of the Universal Commerce Protocol (UCP) conformance suite, cart capability only. Run on 2026-12-18 (UTC).

- **Specification:** `Universal-Commerce-Protocol/ucp` at `85acc4d`.
- **Suite:** `Universal-Commerce-Protocol/conformance` at `71c6aef`.
- **Files:** pins and digests are in `PINS.txt`.

None of this is a conformance result. It measures the suite's cart tests against one reading of the specification, my own.

## Method

1. `reader/ucp_cart_business_v1.py` is an in-process UCP Business for the Cart capability over the REST binding. I wrote it from the specification text and schemas alone. `FREEZE.txt` lists what was read, and also what was not: nothing in the conformance repository beyond its file list, and no UCP implementation.
2. The reader was frozen (`FREEZE.txt`, 2026-12-18T13:17:35Z) after a check against examples printed in the specification only (`selfcheck/spec_examples.py`, 14/14).
3. Then I read the suite and wrote a prediction (`PREDICTION.txt`).
4. I transcribed the eight tests that touch the cart into `harness/run_cart_tests.py`, without running the suite's code:
   - the seven tests in `shopping/cart/cart_test.py`;
   - `shopping/rest/json_bodies_test.py::test_cart_refusal_body_is_json`.
5. I scored the frozen reader once under each of two configurations.
6. I ran 27 one-rule mutants of the reader (`harness/mutants.py`) through the same eight tests, under the second configuration. Each mutant was first checked to change at least one response on probes of my own (`harness/liveness.py`).

## Scores

| Configuration | PASS | FAIL | SKIP |
| --- | ---: | ---: | ---: |
| Suite defaults (`UCP-Agent` profile `http://localhost:8285/profiles/agent.json`) | 1 | 4 | 3 |
| `--agent_profile_url https://platform.example/profiles/agent.json` | 2 | 3 | 3 |

The prediction was 2 / 3 / 3 for the defaults. It missed the first row: I had not noticed that the default agent profile URL is `http`.

**Suite defaults.** The four failures are every test that creates a cart before it checks anything. Each gets `400 invalid_profile_url`, because the reader refuses a profile URL that is not HTTPS. That is what the specification asks of it. Overview, Profile Requirements, Fetching, rule 1: "Implementations **MUST** reject URLs not served over HTTPS." Rule 7 has a loopback exception for local development, but that exception concerns special-use addresses, not the scheme. So under the suite's defaults, a Business that follows rule 1 fails the cart tests that create a cart. Only the JSON-body test, which never creates one, passes.

The suite README's options table says to give `--agent_profile_url` "a public URL that reaches it", and its config example uses an `https` tunnel. It does not say that the default `http` URL will fail a Business that applies rule 1. The local-development path, against the sample server, uses the default.

**With an HTTPS agent profile URL.** The three failures are the cart-to-checkout conversion tests, which call `POST /checkout-sessions`. This reader implements Cart only, so they fail with 404. That is the reader's scope, not a finding about the tests. One thing is worth noting, though. These three tests are gated on the cart capability alone. `test_cart_discount_codes_carry_forward_to_checkout` checks the server profile for both cart and checkout, and these three don't.

The three skips:

- the Actions test, because the flower_shop fixtures declare no `action_item_sku`;
- the discount test, because the reader's profile has no discount extension;
- the embedded test, because the reader's profile has no embedded transport.

## One-rule mutants (HTTPS configuration)

| Result | Mutants |
| --- | --- |
| Caught (a test changes from PASS to FAIL) | 2 of 27: `cancel_returns_after_clear`, `cancel_totals_recomputed_zero` |
| Survived | 25 of 27 |

The surviving mutants change these rules. None of them is noticed by any of the eight tests.

- **Totals and pricing:**
  - the `total` entry removed;
  - `total` not equal to the sum of the other entries;
  - a line total that ignores `quantity`;
  - line rounding by floor instead of half-up (`118.5` becomes `118`);
  - currency `EUR` for a `USD` catalog.
- **Line items on update:**
  - lines appended instead of replaced;
  - line ids not kept across updates;
  - lines carrying `parent_id` not ignored;
  - a `quantity_unit` assertion ignored, so a mismatch is reinterpreted silently.
- **Availability:**
  - stock not checked (the fixtures' `gardenias` has stock 0);
  - an unknown item accepted.
- **Envelope and errors:**
  - `ucp.version` missing;
  - `ucp.status: "error"` on a successful cart;
  - `dev.ucp.shopping.checkout` listed in a cart response's `ucp.capabilities`;
  - an error response that also carries `id` and `line_items`;
  - an unknown cart id answered with an empty cart instead of `not_found`;
  - an unknown cart answered with `404` and no body.
- **Negotiation:**
  - no capability intersection;
  - no protocol-version check.
- **Requests:**
  - request schema not validated (a negative `quantity` accepted);
  - a reused `Idempotency-Key` with a different body re-executed instead of `409`.
- **State kept:**
  - the buyer not kept;
  - `context` dropped;
  - `continue_url` dropped;
  - a canceled cart still readable afterwards.

Two caveats:

- **`buyer_not_kept`** changes one test from FAIL to SKIP, the buyer conversion test, which skips as "not exercised" when the cart drops the buyer. It is not counted as caught.
- **`not_found_html`** answers with 404 and an empty body. The JSON-body test treats an empty body as outside its rule, by design, as its docstring explains.

Some of these rules sit on other pages:

- **Defined on the Checkout page:** totals, line pricing, sale basis and the submission rules. The cart page applies them by reference ("Cart follows Checkout…", "The same totals contract applies to cart and checkout").
- **Defined in the overview:** negotiation, version and envelope.
- **Defined in signatures.md:** idempotency.

The cart requirements catalog (`requirements/catalog/shopping/cart/`) carries the 33 clauses of the two cart pages only. So rules that cart inherits by reference have no cart requirement ID, and no cart test exercises them. Whether the checkout tests cover them on checkout was not measured here.

## A wording difference in the specification

`shopping/cart/rest.md` shows `dev.ucp.shopping.checkout` in the `ucp.capabilities` of every cart response example. Overview, Response Capability Selection, says a Cart response includes cart and discount and does NOT include checkout. The reader follows the selection rule.

## Files

| Path | What it is |
| --- | --- |
| `reader/ucp_cart_business_v1.py` | the frozen reader |
| `selfcheck/spec_examples.py` | the pre-freeze check, examples from the specification only |
| `FREEZE.txt`, `PREDICTION.txt`, `PINS.txt` | the freeze record, the prediction and the pins |
| `harness/run_cart_tests.py` | transcription of the eight tests |
| `harness/mutants.py`, `harness/liveness.py` | the mutants and their liveness check |
| `runs/` | scores and the per-mutant results |

Reproduce:

1. Put the pinned suite's `shopping-agent-test.json` and `shopping/fixtures/flower_shop/` next to `harness/`, under `conformance/`.
2. Run `python3 -I -B harness/run_cart_tests.py reader conformance/shopping/fixtures/flower_shop out.json [--agent_profile_url URL] [--mutant NAME]`.

The suite's own files are not copied here. MIT for the files in this directory.

Disclosure: written with AI assistance (Claude). I ran the reader, the transcription and the mutants myself and am responsible for what is claimed here.

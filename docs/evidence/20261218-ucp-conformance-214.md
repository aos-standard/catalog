---
url: https://github.com/Universal-Commerce-Protocol/conformance/issues/214
api: https://api.github.com/repos/Universal-Commerce-Protocol/conformance/issues/214
created_at: 2026-12-18T13:27:38Z
fetched_at: 2026-12-18T13:30:03Z
body_sha256: 9d2cdd2c06b1e268e05172461379d2e9f91ea199a3b83506dc35c93a77993bc5
note: UCP cart cold run: inherited rules untested on cart (body edited to cite #213)
---
### Describe the bug

The cart page applies several Checkout rules by reference:

- "Cart follows Checkout — Quantity and sale basis";
- "the same totals contract applies to cart and checkout";
- for `line_items`, "Cart follows Checkout's nested line item submission rules".

The cart requirements catalog (`requirements/catalog/shopping/cart/`) holds the 33 clauses of the two cart pages only. So the inherited rules have no cart requirement ID, and no test checks them on a cart. The same holds for the envelope, negotiation and idempotency rules from the overview and `signatures.md`.

To see what that leaves unchecked, I wrote a Business for the Cart capability from the specification text. I froze it, then removed one rule at a time and ran the eight tests that touch the cart against each version (with an HTTPS agent profile URL, see #213). 2 of 27 one-rule mutants were caught, both by the cancel test. These still pass every cart test:

- **Totals and pricing:** no `total` entry; `total` ≠ the sum of the other entries; a line total that ignores `quantity`; floor instead of half-up rounding at the line; `EUR` on a `USD` catalog.
- **Line items:** update appends instead of replacing; line ids not kept across updates; lines with `parent_id` not ignored on update; a mismatching `quantity_unit` assertion reinterpreted silently.
- **Availability:** stock not checked; an unknown item accepted.
- **Envelope:** `ucp.version` missing; `ucp.status: "error"` on a successful cart; an error response that also carries `id` and `line_items`; an unknown cart id answered with an empty cart instead of `not_found`.
- **Negotiation and requests:** no capability intersection; no protocol-version check; request schema not validated; a reused `Idempotency-Key` with a different body re-executed instead of `409`.

Whether the checkout tests cover some of these on checkout I did not measure.

Record, with the frozen Business, the transcription and each mutant: https://github.com/aos-standard/catalog/tree/2cc1310/docs/runs/ucp-cart-cold

### Expected behavior

A few cart tests for the inherited rules would close most of this. The ones that need no new fixtures:

- the totals identity on a created and an updated cart;
- full replacement on update;
- `not_found` after an unknown id;
- `409` on a reused `Idempotency-Key` with a different body.

For an out-of-stock case, the fixtures already declare `gardenias` (stock 0) as `out_of_stock_item`.

Disclosure: assisted by AI (Claude). I wrote the Business, the transcription and the mutants and ran them myself, and I am responsible for what is claimed here.

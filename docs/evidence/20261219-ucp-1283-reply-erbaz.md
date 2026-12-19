---
url: https://github.com/Universal-Commerce-Protocol/ucp/issues/1283#issuecomment-7866819600
api: https://api.github.com/repos/Universal-Commerce-Protocol/ucp/issues/comments/7866819600
created_at: 2026-12-19T12:11:46Z
fetched_at: 2026-12-19T12:11:55Z
body_sha256: 75ea83fdc7057afb25778a5cf33f1a47fefa3a738fe1bc0e39259b439f94fb66
note: Reply to Erbaz on ucp#1283: the MCP cart page has the same four examples; no PR planned from us.
---
@Erbaz thanks for picking this up. I'm not a maintainer, so the question about which side is authoritative is for them. Your reading matches mine.

You're right about MCP. On `main` at `236acdb`, `cart/mcp.md` has the same entry in its Create, Get, Update and Cancel responses (lines 179, 300, 451 and 557), so there are eight examples in total. In `cart/rest.md` they are at lines 140, 230, 351 and 434.

Two things that may help when scoping a PR:

- The profile examples under "Discovery" on both pages also list `dev.ucp.shopping.checkout`. Those look correct, since a profile lists everything the Business supports. The not-found and business-outcome examples already list only the cart.
- The bullets under Response Capability Selection name `create_cart` and `update_cart` only. Get and cancel are covered by the "Cart" row of the table below them.

I don't plan to open a PR for this, so please go ahead if the maintainers agree.

Disclosure: assisted by AI (Claude). I am responsible for what is claimed here.

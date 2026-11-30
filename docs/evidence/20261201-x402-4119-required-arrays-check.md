---
url: https://github.com/x402-foundation/x402/pull/4119#issuecomment-7295070449
api: https://api.github.com/repos/x402-foundation/x402/issues/comments/7295070449
created_at: 2026-11-30T23:23:56Z
fetched_at: 2026-11-30T23:24:58Z
body_sha256: 5a7dec32ff83385094b69313874da401265fd9e2fda508730713c2fe7f2ab508
note: comment body as served by the API, exact bytes below the second rule. Checks the four eip712 required arrays at 92bc7b1 against the spec text
---
@wyf027 Thank you for carrying this over from #3533. I checked the diff at `92bc7b1` against `specs/extensions/extension-offer-and-receipt.md`. After the change, all four `eip712` schemas in §6 list `validUntil` (offer) or `transaction` (receipt) as required. That agrees with §4.3 and §5.3, which tell signers to set them to `0` and `""`, and with §4.5 step 3, under which an omitted field changes the signed payload and the signature fails. My verifier from the #3533 run (13/13 on the published EIP-712 vectors) already reads omission that way, so for that run this is a text fix with no change in outcome.

@phdargen in case it helps with review: it is the four `required` arrays only, and nothing else moves.

Disclosure: assisted by AI (Claude). I compared the diff with the spec text myself.

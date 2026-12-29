# ACP Dispute Resolution Extension, PR #316 at `f47cf9b`: rerun on the 34-case file

At `f47cf9b` Section 4.4 checks each receipt's `reference` against the hash of its own closed mandate, no longer
against `checkout_hash`. The case file in the branch now has 34 cases (sha256 `b7836102…`), and its CONFORMANCE.md
asks for reruns. This is the rerun of the cold reader.

## Results

| Reader | Written against | 34 cases (`b7836102…`) | 6 cases in this directory |
| --- | --- | --- | --- |
| `acp_dispute_check_f47cf9b.py` (sha256 `de0e2016…`) | RFC at `f47cf9b` | **34 of 34** | **6 of 6** |
| `../089d8f9/acp_dispute_check_089d8f9.py` (sha256 `b519d178…`, unchanged) | RFC at `089d8f9` | **4 of 34** | not run |
| `control_ignores_closed_mandates.py`: the first reader, made to ignore `closed_*_mandate` on purpose | | **34 of 34** | **2 of 6** (fails G1 to G4) |

- The old reader follows the old rule, so it rejects every record whose receipts follow the new one. It agrees only on
  D1a to D1d, where the chain is broken under both rules. It accepts D1e, which the new text rejects.
- The published example pair at `f47cf9b` is eligible, and its determination checks with no problems.

## What the 34 cases do not reach

Section 4.4 says that when a closed mandate is present, the provider MUST recompute its hash and use it in place of
the stated one. None of the 34 records carries a closed mandate, and no case expects a `reference_form`. The control
shows the effect: a provider that skips the recomputation still agrees on 34 of 34.

`closed_mandate_cases.json` has six records for that rule, in the same format. All six validate as `DisputeRecord`.

| Case | Record | Expected |
| --- | --- | --- |
| G1 | both closed mandates; references hash the issuer-signed JWT alone | eligible, `sdk` |
| G2 | both closed mandates; references in the `sd_hash` manner | eligible, `earlier` |
| G3 | references equal the stated hashes; the closed mandates hash to other values | `authorization_chain_broken` |
| G4 | stated hashes wrong; references match the recomputed ones | eligible, `sdk` |
| G5 | no closed mandate | eligible, `stated` |
| G6 | only the closed Checkout Mandate, so one hash is recomputed and one is stated | eligible; no `reference_form` expected |

**G6 is a question for the text.** There is one `reference_form` for two receipts. When the two were matched in
different ways, Sections 4.4 and 4.5 do not say which value to return. This reader returns null, and gives the form per
receipt in an extra key.

## The second-author set from #303

`conformance_cases_second_author.json` in https://github.com/DSHCorrectover/atdrp-second-author-cases (commit `cf0a3cd`,
sha256 `81437f3c…`) has 12 cases by another author. They were read as data on 2026-12-27, after the results posted on
#303 were known. The reader was not changed. **It agrees on 6 of 12**: S1, S3, S6, S10, S11, S12. No record in this set
has a closed mandate either, so the gap above is still open.

| Case | Why it differs | In the text at `f47cf9b` |
| --- | --- | --- |
| S2 | The case puts a refund of the whole order on one line. The reader spreads it. | Settled by Section 7.4(1): "allocated pro rata by line amount" |
| S8 | The case expects "undecidable" when `transaction_id` is not `checkout_hash` | Settled by Section 4.4: `not_eligible: authorization_chain_broken` |
| S5 | The conflict is in a `findings` field the schema does not allow. There is no `user_approval`. | Section 7.4(4) records the finding "against the agent platform", so it names a party |
| S7 | Two payment receipts for one mandate, in a field the schema does not allow | Open Question 12: no field shows reuse |
| S9 | Two amounts for one payment, in the same field | Not stated: a DisputeRecord carries one payment receipt |
| S4 | A difference in this reader. It decides "unfulfilled" only when the input gives a time of assessment with a time zone, and the case gives none; its `latest` is a date only. With both supplied it agrees. | Rule 3 does not say what time to use |

S5, S6, S7, S9 and S12 do not validate as `DisputeRecord`: each has one property the schema does not allow.

## The edits

The reader is the `089d8f9` one with four named edits (E-4.4a, E-4.4b, E-4.4c, E-7.4c) and two new readings (R10, R11),
all listed in its header. `build_reader.py` applies them to the frozen file. The reader was frozen before the 34-case
file was opened (`FROZEN.txt`). What the one new case tests was already known from the comments on the PR.

## Limits

- The author of this reader also wrote 33 of the 34 cases and all six G cases. The results show that the reader, the
  cases and the runner agree, not that the expectations are right.
- The mandates in the G cases are synthetic SD-JWT strings with no real signature. No AP2 SDK output was used, and no
  signature is checked.
- R10 is a reading: `earlier` hashes the issuer-signed JWT and its disclosures, each followed by `~`, without a
  key-binding JWT.
- Not covered: settlements (Sections 4.6 and 5.4) and evidence packs (Section 7.4a).
- The runs use the runner in `../harness-7cab286/`, not the one in the branch, which adds `not_evaluable` and prints
  the file's sha256. Both compare the keys in `expect` in the same way.

## Reproduce

```
DISPUTE_PROVIDER_CMD="python3 -I -B cold_reader_provider.py acp_dispute_check_f47cf9b.py" \
  node ../harness-7cab286/scripts/run_dispute_conformance.js closed_mandate_cases.json
```

For the 34 cases, fetch `conformance_cases.json` at `f47cf9b` (`upstream_pins_f47cf9b.txt`) and pass its path. CC0.

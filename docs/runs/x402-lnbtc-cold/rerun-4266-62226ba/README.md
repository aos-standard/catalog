# A reader written from the rewritten `trusted_proxy` sentence on PR #4266: 205/206, and both forwarded-hop cases bind

MajorTal asked for this rerun in x402#4266 on 2026-12-15, after rewriting the vectors README sentence on
`config.trusted_proxy` in `62226ba`. Run on 2026-12-15 (UTC).

At `62226ba` only `README.md` changed. `exact_lnbtc.json` and `scheme_exact_lnbtc.md` are byte for byte the same as at
`dc77b23` (`upstream_pins_62226ba.txt`). So reader v2, unchanged, scores exactly as before (203/206), and still refuses
`forwarded-host-hop` and `forwarded-proto-hops`: it encodes the earlier reading. The new question is whether the new
sentence, read on its own, leads a reader to the fixture's outcomes. That needs a new reader.

- `reader/lnbtc_binding_v3.py` is the frozen `../reader/lnbtc_binding_v1.py` plus one change, written from the
  `62226ba` sentence and nothing else. With `trusted_proxy: true`, every comma-separated hop of `Host`, `:authority`
  and `X-Forwarded-Host` must be a well-formed authority, every hop of `X-Forwarded-Proto` must be a scheme token, and
  when any authority hop is present the authority in `url` must equal one of them, in any position. Neither `Host` nor
  any hop is compared with `public_origin`. Without a trusted proxy, v3 is v1.
- Kept from v1, because the sentence does not address them: an authority is required, `Host` and `:authority` must
  not differ, and the framework URL must name the configured origin.
- Frozen before the run (`FROZEN_V3.txt`, committed before any case was run). Exposure: the forwarded-header cases'
  expected outcomes were known before v3 was written, so this tests how the sentence reads, not a blind run.

| Section | Cases | v1 (2026-11-14) | v2 (2026-11-18) | v3 |
| --- | ---: | ---: | ---: | ---: |
| `http_server_adapter` | 47 | 42 | 45 | 47 |
| all five sections | 206 | 200 | 203 | 205 |

`forwarded-host-hop` and `forwarded-proto-hops` now bind, with the fixture's request hash. The four rejection cases
that v2 fixed still agree. The remaining difference in outcome is `invoice-nonzero-padding-n`, the reader's padding gap
from the 2026-11-14 run. `request-origin-not-configured` and `invoice-nonzero-padding` differ in the reason only, as
before.

## One reading the fixture does not separate

In `forwarded-host-hop` the `url` authority matches the first hop of `X-Forwarded-Host`. A reader that compares the
`url` authority with the first `X-Forwarded-Host` hop only, instead of with any hop, scores the same 205/206
(`mutant_first_hop.diff`, applied to v3, same inputs). No case in this fixture has the match in a later hop, so
"in any position" is not pinned by a vector.

Files: `reader/`, `run_v3.json`, `run_v3.stdout`, `score_v3.json`, `FROZEN_V3.txt`, `mutant_first_hop.diff`,
`upstream_pins_62226ba.txt`, `SHA256SUMS`. MIT. Reproduce: `python -I ../reader/split_inputs.py exact_lnbtc.json inputs.json`,
then `python -I reader/run_blind_v3.py inputs.json run_v3.json`, then
`python -I ../reader/score_v2.py run_v3.json exact_lnbtc.json score_v3.json`. The runner needs
`../reader/lnbtc_binding_v1.py` and `lnbtc_payment_v1.py` next to it.

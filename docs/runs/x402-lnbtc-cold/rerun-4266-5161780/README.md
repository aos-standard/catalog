# The later-hop case at `5161780`: reader v3 binds it, the first-hop mutant refuses it

In x402#4266 on 2026-12-16, MajorTal added `forwarded-host-later-hop` in `5161780`, after the 2026-12-15 rerun
(`../rerun-4266-62226ba/`) found that no case separated "any hop" from "the first hop". Run on 2026-12-18 (UTC).

At `5161780`, `README.md` and `scheme_exact_lnbtc.md` are byte for byte the same as at `62226ba`. `exact_lnbtc.json`
adds one `http_server_adapter` case and changes nothing else (`upstream_pins_5161780.txt`). The new case has
`Host: internal:8080` and `X-Forwarded-Host: proxy:8080, api.example.com`, with the `url` authority matching the
second hop.

Nothing was rewritten for this run. Reader v3 and `mutant_first_hop.diff` are the files in `../rerun-4266-62226ba/`,
byte for byte; v3 was frozen on 2026-12-15, before this case existed.

| Section | Cases | v3 at `62226ba` | v3 at `5161780` | first-hop mutant at `5161780` |
| --- | ---: | ---: | ---: | ---: |
| `http_server_adapter` | 47 / 48 | 47 | 48 | 47 |
| all five sections | 206 / 207 | 205 | 206 | 205 |

- v3 binds `forwarded-host-later-hop` with the fixture's request hash (`0d6623f7…`, the same as `forwarded-host-hop`).
- The first-hop mutant refuses it (`invalid_exact_lnbtc_request_binding`, "url authority is not one of the authority
  hops"). It is the only case where the two differ, so "in any position" is now pinned by a vector.
- The remaining difference for v3 is `invoice-nonzero-padding-n`, the reader's padding gap from the first run.

Files: `run_v3.json`, `run_v3.stdout`, `score_v3.json`, `run_mut.json`, `score_mut.json`, `upstream_pins_5161780.txt`,
`SHA256SUMS`. MIT. Reproduce as in `../rerun-4266-62226ba/README.md` with the `5161780` fixture; for the mutant, apply
`../rerun-4266-62226ba/mutant_first_hop.diff` to a copy of `lnbtc_binding_v3.py` first.

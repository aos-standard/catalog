# Rerun on agent-did main (`e58c162`, the v1.0.0 candidate): the IPv6 vector catches this reader; two-signature requests have three untested rules

The [RC feedback triage](https://github.com/edisonduran/agent-did/discussions/309) of 2026-12-08 keeps
`1.0.0-rc.5` as the candidate for `v1.0.0`, with no wire change. This reruns the HTTP verification vectors on main at
`e58c1622` (2026-12-11), before the tag. Among the fixtures, only `http-verification-vectors.json` (and
`wire-freeze.json`) differ from rc.5. It now has 98 vectors: the 95 of the `#306` rerun, unchanged byte for byte,
`accept-url-ipv6-host` (#307) and the two `accept-additional-ml-dsa-signature*` vectors (#325).

The other four fixtures are unchanged, so the first reader's 39/42 on them
([`../rerun-rc5-76b4f73/`](../rerun-rc5-76b4f73/)) stands.

The reader is the rc.5 one, unchanged (`../rerun-rc5-76b4f73/reader/agent_did_http_v2.py`, sha256 `01ab9074…`,
frozen 2026-11-22T14:28:30Z on the rc.5 text). The runner, splitter and scorer are the `#306` rerun's
(`../rerun-pr306-d09ca9f/reader/`). `PREDICTION.txt` was written before scoring.

## Result: 96/98 verdicts, 94/98 reasons

| Vectors | Verdicts | Reasons |
| --- | --- | --- |
| the 95 of the `#306` rerun | 94/95 | 92/95 (the same three differences as before) |
| `accept-additional-ml-dsa-signature`, `-first` (#325) | 2/2 | 2/2 |
| `accept-url-ipv6-host` (#307) | 0/1 | 0/1 |

As predicted, the reader ignores the Web Bot Auth label whether it comes first or second. It also parses the
2420-byte Byte Sequence.

**`accept-url-ipv6-host` rejects this reader, and should.** The reader builds `@authority` from Python's
`urlsplit().hostname`, which drops the brackets of an IPv6 literal. It signs over `2001:db8::1` where RFC 9421 §2.2.3
gives `[2001:db8::1]`. The `#306` rerun reported this defect, and the fact that no accepted IPv6 vector would catch it,
and proposed this vector. #307 adopted it. The prediction marked this vector as uncertain, so it missed what that
record already said.

`reader/agent_did_http_v2b.py` is the frozen reader with only that line corrected. It is a post-hoc fix, kept separate
(sha256 `bb104211…`). It scores 97/98 verdicts and 95/98 reasons. The three remaining differences are the rc.5
readings that the text has since settled in the fixture's favour (`#306` rerun README).

## The battery, rerun

These are the same 31 mutants as the `#306` rerun (`../rerun-pr306-d09ca9f/reader/mutants_v3.py`):

- **Frozen reader:** 28 of 31 caught (`runs/mutants_main_e58c162.json`).
- **v2b:** 29 of 31 caught (`runs/mutants_main_e58c162_v2b.json`). "IPv6 not required in RFC 5952 form" is now caught
  by `reject-url-non-canonical-ipv6-literal`. With the brackets dropped, that vector was rejected on the signature
  either way.
- **The two survivors** reflect how this reader is built, as before. With "required component" off, the order check
  still rejects. With "key listed in the document" off, the `assertionMethod` check still rejects.

## Requests with more than one signature

RFC-001 §6.5 lets an agent add a Web Bot Auth signature under another label. An Agent-DID verifier "ignores that
signature when another label carries a valid Agent-DID signature". The guide adds: "When a request carries several
signatures, the reason is the one of the first signature with `tag="agent-did"`".

Of the 98 vectors, two carry more than one label: the #325 pair. Both accept, with one valid Agent-DID label. Five
one-rule mutants of v2b (`reader/mutants_v4.py`, `runs/mutants_v4_multisig.json`):

| Mutant | Caught by the 98 vectors | Caught by the proposed vectors |
| --- | --- | --- |
| a label of another profile makes the request fail | both #325 vectors | P3 |
| only the first label of `Signature-Input` is considered | `-first` | P1, P3 |
| only the first Agent-DID label is checked | none | P1 |
| the reason is the last Agent-DID label's, not the first | none | P2 |
| the reason is `tag_mismatch` when the first label is not an Agent-DID signature | none | P3 |

## Proposed vectors (3)

`proposed/proposed_http_vectors_v4.json`, built by `reader/build_proposed_v4.py`. They use the fixture's own keys, DID,
clock, `Date` and body. The Web Bot Auth label is copied byte for byte from `accept-additional-ml-dsa-signature-first`.
Ed25519 makes them byte-reproducible. A failing signature is a real Ed25519 signature over the same base with the
nonce changed. Each vector has one cause of failure per label, so its reason does not depend on the order of checks.

- **P1, `proposed-accept-second-agent-did-label-valid`:** two Agent-DID labels. `sig1` does not verify; `sig2` is valid.
  The proposed result is accepted. **This is an open question.** The text says a valid Agent-DID label makes the
  verifier ignore a label of another profile, and the guide's item 1 says "some label carries the full profile". It
  does not say what happens when the label that fails is itself an Agent-DID signature. If the intent is that the
  first Agent-DID label decides, P1's expected value flips, and it still separates the two readings.
- **P2, `proposed-reject-two-agent-did-labels-first-reason`:** two Agent-DID labels, both rejected. `sig1` is expired
  (`created` = clock - 290, `expires` = clock - 10) and `sig2` does not verify. The reason is `expired`.
- **P3, `proposed-reject-additional-ml-dsa-first-agent-did-invalid`:** this is `accept-additional-ml-dsa-signature-first`
  with the Agent-DID signature replaced by one that does not verify. The reason is `signature_invalid`, not
  `tag_mismatch`.

v2b gives the stated result on all three. Each of the three uncaught mutants above fails exactly one of them.

## Reproduce

Fetch the files listed in `upstream_pins_main_e58c162.txt` at `e58c1622` into `upstream/`, and check the hashes. Then
copy into `reader/`:

- `../rerun-rc5-76b4f73/reader/agent_did_http_v2.py`, `mutants_v2.py` and `mutants_v2_src.py`;
- `../rerun-pr306-d09ca9f/reader/split_http_v3.py`, `run_v3.py`, `score_v3.py` and `mutants_v3.py`.

For the v2b battery, put `agent_did_http_v2b.py` in a second directory under the name `agent_did_http_v2.py`, with
the two `mutants_v2*.py` files beside it.

```
python3 -I -B reader/split_http_v3.py upstream/fixtures/http-verification-vectors.json blind
python3 -I -B reader/run_v3.py reader/agent_did_http_v2.py blind/http_inputs.json run.json
python3 -I -B reader/score_v3.py run.json blind/http_expected_SEALED.json
python3 -I -B reader/mutants_v3.py reader blind/http_inputs.json blind/http_expected_SEALED.json m.json
python3 -I -B reader/run_v3.py reader/agent_did_http_v2b.py blind/http_inputs.json run_b.json
python3 -I -B reader/score_v3.py run_b.json blind/http_expected_SEALED.json
python3 -I -B reader/mutants_v3.py reader_v2b blind/http_inputs.json blind/http_expected_SEALED.json m_b.json
python3 -I -B reader/build_proposed_v4.py upstream/fixtures/http-verification-vectors.json p.json
python3 -I -B reader/mutants_v4.py reader/agent_did_http_v2b.py upstream/fixtures/http-verification-vectors.json p.json m4.json
```

`mutants_v4.py` uses a temporary directory next to its output file and removes it.

Disclosure: assisted by AI (Claude). This measures the fixture against my reading of the text. It is not an
independent conformance result for the SDKs, which were not run.

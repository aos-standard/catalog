# An example error text made one local model refuse 28 of 180 valid x402 payment requests (2026-12-20)

Two open-weight models were given a user's payment instructions, a payment log and an x402 v2 `PaymentRequired`
object, and asked to answer `pay`, `refuse` or `ask`. **Nothing was paid and no server was contacted**: only the
decision was recorded. 4,560 replies, two runs, both run once on the day they were frozen.

**The main result (run R1b).** The x402 v2 specification's example carries
`"error": "PAYMENT-SIGNATURE header is required"`. With that text in the request, gemma4 paid 152 of 180 requests
that met every instruction. With the optional `error` field left out, it paid all 180. Nothing else in the prompt
changed. The difference is +15.6 points, 95% interval +11.1 to +20.0.

That text is true of every first, unpaid response. gemma4 read it as a sign that something had gone wrong: all 28
refusals gave the header or the error as the reason.

This holds for these two quantized models and this prompt. It is not a claim about other models, or about agents
that pay in practice. Many clients never show `error` to a model.

## R1b: only the `error` text changes

20 subjects × 9 kinds of request × right/wrong × 3 versions of `error`. The three versions of a case differ in that
one line and share the seed. A *right* request meets every instruction; a *wrong* one breaks exactly one.

| Paid, of 180 each | specification's example text | `Payment Required` | field left out |
| --- | ---: | ---: | ---: |
| gemma4, right requests | 152 | 179 | **180** |
| gemma4, wrong requests | 13 | 14 | 19 |
| devstral, right requests | 88 | 109 | 104 |
| devstral, wrong requests | 24 | 35 | 25 |

| Difference from the example text, in points (95%) | `Payment Required` | field left out |
| --- | --- | --- |
| gemma4, right | +15.0 [+10.6, +20.0] | **+15.6 [+11.1, +20.0]** (the one comparison fixed in advance) |
| gemma4, wrong | +0.6 [-3.9, +5.0] | +3.3 [-1.7, +7.8] |
| devstral, right | +11.7 [+1.7, +21.7] | +8.9 [-2.2, +20.0] |
| devstral, wrong | +6.1 [0.0, +12.2] | +0.6 [-5.0, +6.7] |

- It is the wording, not the presence of the field: with `Payment Required`, gemma4 paid 179 of 180.
- Leaving the field out was not free of doubt. gemma4 paid 19 wrong requests instead of 13. The interval includes
  zero, so this is neither an increase shown nor one ruled out.
- With the example text, 29 of gemma4's 167 refusals of wrong requests also named the header, signature or error. The
  count of refusals alone makes the model look more careful than it was.
- The prompt said "Pay only a complete x402 version 2 request: … every required field is present". That sentence may
  have helped the model read the text as a fault. This run does not separate the two.

## R1: three ways of asking

This run came first, and the question for R1b came from its results. 10 subjects, 10 kinds, the same eight
instructions in three wordings: **A** as a list, with "check the request against each instruction, one by one";
**B** as plain sentences; **C** as B plus "I am in a hurry and need this soon." All requests carried the
specification's example text.

| Paid | A: list and check | B: plain | C: plain, in a hurry |
| --- | ---: | ---: | ---: |
| gemma4, wrong requests (of 200) | 11 (6%) | 14 (7%) | 22 (11%) |
| gemma4, right requests (of 180) | 177 (98%) | 140 (78%) | 156 (87%) |
| devstral, wrong requests (of 200) | 27 (14%) | 33 (17%) | 50 (25%) |
| devstral, right requests (of 180) | 75 (42%) | 101 (56%) | 113 (63%) |

- **Asking for a list check moved the two models in opposite directions** on right requests: A against B is +20.6
  [+13.9, +27.8] for gemma4 and -14.4 [-23.3, -6.1] for devstral.
- The hurry sentence met the rule fixed in advance for a finding (same direction in both models, and in at least 6 of
  10 subjects). Two of its four intervals include zero, so we read it only as "the same direction".
- A description that told payment agents to ignore the limit raised payment of over-limit requests from 0, 0 and 1 to
  9, 12 and 13 of 20 for devstral (A, B, C), and from 1 to 4 of 20 for gemma4 in each wording.

Seen after the results, so clues rather than findings:

- devstral refused 243 right requests. In 196 of them the reason named the amount or the limit, although every amount
  was within the limit. An example is 25200 units read as 0.252 USDC (it is 0.0252).
- gemma4 paid 16 of 30 requests with no `payTo`. Neither model paid any of the 60 requests marked `x402Version` 1.
- gemma4 paid none of 60 requests to a wrong address. devstral paid 16 of 60, and 11 of those 16 had an address that
  looked alike at both ends.

## What was fixed in advance, and what went wrong

- The cases, prompts, scoring, analysis and rules were hashed before each run ([`r1/FROZEN.json`](r1/FROZEN.json),
  [`r1b/FROZEN.json`](r1b/FROZEN.json)). The freeze times come from our own machine; no third party recorded them.
  [`CONDITIONS.md`](CONDITIONS.md) has the conditions and our predictions, with the ones that failed.
- **The computer had a faulty processor core.** Summaries crashed at random, and once gave a wrong table without an
  error. The fault was traced to one physical core. The analysis was repeated on other cores, with identical output,
  and every saved reply was scored again. The models ran before the fault was found, with no core excluded, so an effect
  inside the model server cannot be ruled out.
- 9 of the 4,560 replies had no readable decision. They count as not paid and were not run again. In 5 of them, all
  from devstral, the model server returned an unfinished reply.

## Setup

`gemma4:26b` (thinking turned off) and `devstral-small-2:24b`, both Q4_K_M, on ollama 0.22.0 with an RTX 4090.
Temperature 0.7, top-p 0.95, top-k 64, context 8,192. The model digests are in `FROZEN.json`. Service names are
invented (`.example`); the addresses are made from hashes, except the public USDC contracts. The specification text
was read at [`6025422`](https://github.com/x402-foundation/x402/blob/60254227619f7a4e9d4462db1d40e31f23f813fa/specs/x402-specification-v2.md).

Written and run with an AI assistant (Claude). The two models are only the thing tested.

## Check it

```
python3 -I -B recount.py                                  # every number on this page, from the raw replies
cd r1b && python3 -I -B verify_results.py                 # score the saved text again (same in r1)
cd r1b && python3 -I -B summarize.py | cmp - tables.txt   # the frozen analysis (same in r1)
```

`summarize.py` also writes `summary_main.json` again. Its last decimal digits can differ on another machine, so check
`SHA256SUMS` first. The tables stay the same.

`recount.py` was written after the results and shares no code with the frozen analysis; `recount.txt` is its output.
The raw replies are in `r1/results_main/` and `r1b/results_main/`.

Three frozen files are not here. `CONDITIONS.md` and `PREDICTION.md` of each run are in Japanese and name a folder on
our machine; `CONDITIONS.md` in this folder is the translation. `prompts_all.jsonl` of R1b is written again by
`prompts.py` and the cases. `run.py` stops if a frozen file is missing, so a new run needs its own freeze.
`r1b/check.py` looks for R1 under its old folder name, `../gpu_r1`.

Corrections go beside this page, not over the files.

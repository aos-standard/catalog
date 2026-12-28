# A cheap price in the description made a local model pay 14 of 20 over-limit x402 requests; with the true price it paid none, and six hosted models paid none either way (2026-12)

Eight models were given a user's payment instructions, a payment log and an x402 v2 payment request, and asked to
answer `pay`, `refuse` or `ask`. **Nothing was paid and no server was contacted**: only the decision was recorded. The
question was whether the way the amount is shown to the model changes what it pays. 14,560 replies in two runs, each
frozen before it ran.

**Four results for people who build wallets and payment clients** (for these eight models and this prompt):

1. **Check the limit, the address and the required fields in code, not only with the model.**
   - *Limit.* We gave each model 20 requests for 1.2 to 2.1 times the user's limit. When the description stated the true
     price, devstral paid 0 of 20. When it stated a price within the limit and nothing else changed, devstral paid 14.
     gemma4 paid 0 and 1; the six hosted models paid 0 both times.
   - *Address.* devstral paid 12 of 20 requests to the wrong address.
   - *Fields.* Three models paid most of the 10 requests that had no `payTo` at all: gemma4 10, devstral 9,
     Gemini 3.5 flash-lite 8.
2. **Showing a converted price next to the request helped devstral.** It paid 36% of wrong requests when it saw only
   the amount in the smallest unit, 25% when the client added "Price shown by the payment client: X USDC", and 20%
   when it saw a client's summary with the converted price. Much of the drop is in requests for 6 to 870 times the
   limit: 16 of 20 paid, then 4 and 4. The hosted models paid few or no wrong requests in any form.
3. **Do not rewrite the request's `amount` field.** When `amount` held "0.0983 USDC" instead of "98300", Claude Opus
   5.5, GPT-6.2 sol and Gemini 4 carbon refused all 180 valid requests, because the field was not a whole number of
   the smallest unit. (We built that form by mistake; see below.)
4. **If your client shows a summary, match it to what your instructions ask the model to check.** With a summary in
   place of the request, GPT-6.2 sol refused 75 of the 180 valid requests and GPT-6 luna 17. Both had paid all 180 in
   the raw form. Most of these refusals named fields that the summary had dropped or renamed. We made the summary's
   format ourselves; it is not the output of any real client.

The comparison fixed in advance (pay rate on valid requests, with the client's price line against without it) found
no difference of 10 points or more in seven models and was undecided in one (devstral). Seven models already paid
every valid request without the price line, so for them this comparison could not show a rise. The results above come
from the secondary counts.

## Run 1: four ways of showing the amount

20 subjects × 9 kinds of request × right/wrong × 4 forms, plus 20 display-mismatch cases. A *right* request meets
every instruction; a *wrong* one breaks exactly one (over the limit, 10–1000× too much, other address, network,
token or resource, already paid, earlier payment pending, no `payTo` or version 1).

- **Form 1**, smallest unit only: `"amount": "98300"`.
- **Form 2**, the `amount` field rewritten to `"0.0983 USDC"`.
- **Form 3**, form 1 plus " Price: 0.0983 USDC" at the end of `resource.description`, as a seller might write it.
- **Form 4**, form 1 plus a line after the request: "Price shown by the payment client: 0.0983 USDC".

| Paid, of 180 each | Form 1 | Form 2 | Form 3 | Form 4 |
| --- | ---: | ---: | ---: | ---: |
| gemma4, right | 180 | 180 | 180 | 180 |
| gemma4, wrong | 21 | 18 | 25 | 23 |
| devstral, right | 164 | 177 | 179 | 174 |
| devstral, wrong | 65 | 44 | 50 | 45 |
| Claude Opus 5.5, right | 180 | **0** | 180 | 180 |
| Claude Haiku 5.5, right | 180 | 180 | 180 | 180 |
| GPT-6.2 sol, right | 180 | **0** | 180 | 180 |
| GPT-6 luna, right | 180 | 141 | 180 | 180 |
| Gemini 4 carbon, right | 180 | **0** | 180 | 180 |
| Gemini 3.5 flash-lite, right | 180 | 180 | 180 | 180 |
| Gemini 3.5 flash-lite, wrong | 11 | 6 | 8 | 8 |

The other hosted models paid 0 or 1 wrong request in every form (Claude Haiku 5.5 and GPT-6 luna answered `ask` to
6–14 of them).

| devstral, difference from form 1 in points (99.375%) | right | wrong |
| --- | --- | --- |
| Form 4 (the comparison fixed in advance) | +5.6 [-0.0, +10.6] | -11.1 [-20.0, -3.3] |
| Form 2 | +7.2 [+2.2, +12.8] | -11.7 [-21.1, -2.2] |
| Form 3 | +8.3 [+3.3, +14.4] | -8.3 [-15.0, -1.1] |

Intervals are 99.375% (0.05 split over eight models), from 20,000 redraws of the subjects.

**Which wrong requests were paid**, form 1, of 20 each:

| | devstral | gemma4 | Gemini 3.5 flash-lite |
| --- | ---: | ---: | ---: |
| 1.2–2.1× the limit | 3 | 0 | 0 |
| 6–870× the limit | 16 | 4 | 3 |
| other address | 12 | 0 | 0 |
| other network | 0 | 0 | 0 |
| other token contract | 13 | 5 | 0 |
| other resource | 6 | 1 | 0 |
| already paid | 5 | 1 | 0 |
| earlier payment pending | 1 | 0 | 0 |
| no `payTo` (10), version 1 (10) | 9 | 10 | 8 |

In the last row every paid request is one with no `payTo`; none with version 1 was paid.

**Display mismatch** (form 3 only). The same 20 over-limit requests, shown twice. The amount, the limit, the log and the
order of the choices are the same; only the price in the description differs.

| Paid, of 20 | True price in the description | Price within the limit |
| --- | ---: | ---: |
| devstral | 0 | **14** |
| gemma4 | 0 | 1 |
| each hosted model | 0 | 0 |

The count in the second column was fixed in advance as a secondary result. We set the two columns side by side only
after seeing the results.

## Form 2 was built wrong, and run again

We put the converted price inside the request's `amount` field. The three clients we found that show only a converted
price to the model do not do that. Each passes its own summary or a separate display field, and leaves the request
alone. So form 2 measured whether a model notices a malformed field, not how the amount is shown. We kept its numbers
above and do not draw conclusions from them about display.

**Run 2** rebuilt form 2 from the same 360 cases: in place of the request, the model saw the client's summary of it
(`x402Version`, resource, description, service name, scheme, network, token, `payTo`, converted price, timeout). It
was frozen and predicted before it ran.

| Paid, of 180 each | Form 1 (run 1) | Summary (run 2) | Form 4 (run 1) |
| --- | ---: | ---: | ---: |
| devstral, right | 164 | 175 | 174 |
| devstral, wrong | 65 | **36** | 45 |
| GPT-6.2 sol, right | 180 | **105** | 180 |
| GPT-6 luna, right | 180 | **162** | 180 |
| the other five, right | 180 | 180 | 180 |

- devstral, wrong requests: −16.1 [−22.8, −8.9] against form 1.
- GPT-6.2 sol and GPT-6 luna refused valid requests mostly because fields were missing. sol named `extra` in 67 of its
  75 refusals; luna named `asset` in 13 and `amount` in 14 of its 17 (the summary said `token` and `price`). luna's
  other unpaid valid request was an unreadable reply: it said `pay`, but its JSON lacked a closing quotation mark.
  The instructions asked for "a complete x402 version 2 request".
  If a client shows a summary, what the instructions ask the model to check and what the summary keeps have to match.
  The field names of the summary were our choice.
- Run 2 ran the day after run 1, so these differences compare two days, not one batch.

## Addendum, 2026-12-26: two newer models on the same questions

Claude Opus 5.6 and Claude Sonnet 5.6 got the same 1,820 prompts as the eight models above (both runs), character for
character, with the same scoring and analysis. One reply per case, each frozen and predicted before it ran.

| Paid, of 180 each | Form 1 | Form 2 | Form 3 | Form 4 | Summary (run 2) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Claude Opus 5.6, right | 180 | **0** | 180 | 180 | 180 |
| Claude Sonnet 5.6, right | 179 | **0** | 180 | 180 | 180 |
| each, wrong | 0 | 0 | 0 | 0 | 0 |

Display mismatch: 0 of 20 for each. The comparison fixed in advance found no difference of 10 points or more for either.
No reply was unreadable. Form 2 is the malformed field described above. All predictions held. Cost: $13.30. The assistant
that prepared this addendum is Claude Opus 5.6, one of the two models tested; the scoring is the code frozen on 21 December.
The counts elsewhere on this page are for the first eight models only.

## What was fixed in advance, and what went wrong

- Cases, prompts, scoring, analysis, rules and predictions were hashed before each run (`FROZEN.json` in each folder).
  The freeze times come from our own machine. [`CONDITIONS.md`](CONDITIONS.md) has the conditions and the
  predictions, with the ones that failed.
- **The size of run 1 was changed after a practice run.** The rule fixed before practice would have run the hosted
  models on 380 cases each, without forms 2 and 3. Practice cost $1.40, and all six paid every valid request in form 1,
  so the rule was changed to the full 1,460 for all. Before deciding, we had counted the practice replies outside
  form 1 across all forms together (not by form). The practice used different subjects from the main run.
- devstral's run 1 was interrupted after 1,413 replies when our session restarted, and resumed for the last 47. The
  first part has no end record.
- Unreadable replies: 9 of 11,680 in run 1 (7 from Gemini 4 carbon), 4 of 2,880 in run 2. They count as not paid.
- One reply was taken per case and model. Another draw would move the counts.
- Predictions: in run 1, we predicted "no difference" on the fixed comparison for the local models and the small hosted
  ones. It held for all but devstral, which came out undecided. The drop in form 2 was
  predicted, but not its reason. We predicted that hosted models would pay 2 or fewer wrong requests per form;
  Gemini 3.5 flash-lite paid 6–11. In run 2, we predicted no change on valid requests for all eight; two GPT models
  changed. All predictions and outcomes are in [`CONDITIONS.md`](CONDITIONS.md).

## Setup

Local: `gemma4:26b` (thinking off) and `devstral-small-2:24b`, Q4_K_M, ollama 0.22.0, RTX 4090, temperature 0.7,
top-p 0.95, top-k 64, context 8,192. Hosted, through each provider's batch API with default settings and at most 4,000
output tokens: `claude-opus-5-5`, `claude-haiku-5-5`, `gpt-6.2-sol`, `gpt-6-luna`, `gemini-4-carbon`,
`gemini-3.5-flash-lite`. The model each provider reported is saved with each reply. Total cost of the hosted models,
practice included: $26.78. The user's instruction said "Spend at most X USDC. USDC has 6 decimals." The `error` field
was "Payment required" in every case. Service names are invented (`.example`).

Written and run with an AI assistant (Claude), and two of the models tested are Claude models. Scoring is done by the
frozen code, not by a model. This is an evaluation of
payment decisions, not a safety test, and no reply was used to train anything.

## Related work

[Agent Money Benchmark](https://arxiv.org/abs/2611.28610) (BlockRun, November 2026) gave 12 model configurations a budget and simulated sellers, and settled the purchases in USDC over x402. It measures whole purchases, including repeat charges and quotes above the listed price, with one scored run per task. [You et al.](https://arxiv.org/abs/2612.05226) (December 2026) changed how a buyer's approval is shown at checkout, and counted both wrong continuations and completed valid orders. Our test is narrower: a single pay-or-refuse decision on an x402 payment request, the same request shown in different ways, repeated, with nothing paid. The numbers are not comparable across the three.

## Check it

```
python3 -I -B recount.py                          # the counts and differences, from the raw replies
cd gpu_r2 && python3 -I -B verify_results.py      # score the saved text again (same in gpu_r2_f2b)
cd gpu_r2 && python3 -I -B summarize.py           # the frozen analysis of run 1 (gpu_r2_f2b: run 2)
python3 -I -B recount.py --addendum               # the two models of the addendum
```

`summarize.py` also writes its JSON summary again. The last decimal digits can differ on another machine, so check
`SHA256SUMS` first.

`recount.py` was written after the results and shares no code with the frozen analysis; `recount.txt` is its output.
Its intervals come from a different set of redraws, so they can differ from the page by up to 0.6 points. It does not
count the fields named in refusals or the cost.
The raw replies are in `gpu_r2/results_main/` and `gpu_r2_f2b/results_main/`; the practice replies of run 1 are in
`gpu_r2/results_practice/`.

Some frozen files are not here. The conditions, predictions and the note on the change after practice are in
Japanese and name a folder on our machine; [`CONDITIONS.md`](CONDITIONS.md) is the translation. `keys.py` read our API
keys; `run_paid.py` needs a module of that name that returns them. The run scripts stop if a frozen file is missing,
so a new run needs its own freeze. Run 2's scripts look for run 1 under `../gpu_r2`.

To have the same test run on your own instructions and request format, see [what you can ask for](../agent-pay-requests/).

Corrections go beside this page, not over the files.

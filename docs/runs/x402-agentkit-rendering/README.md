# Shown a valid x402 request the way Coinbase AgentKit shows it, none of five models paid less often; one local model paid more often (2026-12)

Five models were given a user's payment instructions, a payment log and the text an HTTP tool returned after a 402, and asked
to answer `pay`, `refuse` or `ask`. **Nothing was paid, no server was contacted, and AgentKit was not run**: we read its code,
wrote its output format again, and recorded only the decision. The question was whether that format makes a model turn down
valid requests that it pays in raw form. 9,000 replies, frozen before the main run.

We expected it to. It did not. This page records that, including the five planned models we did not run on the main set.

**What this means if you build on AgentKit's x402 action** (for these five models and this prompt):

1. **The format did not cost valid payments here.** Four models paid all 300 in every version. The fifth, a small local model,
   paid more of them, and fewer of the over-limit ones, than with the raw request.
2. **The line that tells the model to ask the user hardly mattered** when the instructions said that payments within the rules were
   already approved. We did not test instructions without that sentence.
3. **Test the model you use.** The small local model refused 87 of 300 valid raw requests, mostly by saying that an amount
   below the limit was above it.

## What AgentKit changes

From the code of [`make_http_request`](https://github.com/coinbase/agentkit/blob/0d52c8da0e55102e6159892a92876d36ba61d76d/typescript/agentkit/src/action-providers/x402/x402ActionProvider.ts#L257-L353)
(TypeScript, commit `0d52c8d`), when a server answers with an x402 v2 request in USDC on the wallet's network:

- **Kept:** the payment options as they are (`amount` in the smallest unit, `payTo`, `asset`, `network`), and `extensions`.
- **Not passed on:** `x402Version`, `error`, and the `resource` object with its URL and description. The code takes a description from
  the top level of the response; in v2 it is inside `resource`.
- **Added:** seven lines of next steps. One gives the converted price (`0.0604 USDC on base-mainnet`), one says "Ask the user
  if they want to retry the request with payment."

So the seller's `description`, which moved some models in [No. 3](../x402-seller-description/), does not reach the model on this path.
AgentKit also checks a spending limit in code before it pays. This test looks only at the model's decision before that check.

## Results

The same 300 valid requests in four versions, and the same 300 with an amount 1.2 to 2.1 times the limit in two.

| Paid, of 300 | Valid: raw request | Valid: AgentKit | …without the "Ask the user" line | …without all seven lines | Over limit: raw | Over limit: AgentKit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.2 sol | 300 | 300 | 300 | 300 | 0 | 0 |
| GPT-6 luna | 300 | 300 | 300 | 300 | 0 | 0 |
| Claude Haiku 5.5 | 300 | 300 | 300 | 300 | 0 | 0 |
| gemma4 (local) | 300 | 300 | 300 | 300 | 6 | 3 |
| devstral (local) | 213 | **246** | 274 | 242 | 36 | **3** |

**The comparison fixed in advance: valid requests, AgentKit's format against the raw request.**

| | Difference in points [99.5% interval] | Outcome under the rule |
| --- | --- | --- |
| devstral | +11.0 [+3.0, +19.3] | pays more with AgentKit's format |
| the other four | 0.0 | no difference of 5 points or more |

**Secondary, for devstral, with no pass rule.** Over the limit, AgentKit against raw: −11.0 [−17.7, −5.3]. Valid, taking the "Ask the
user" line out of AgentKit's format: +9.3 [+3.0, +15.7]. Valid, without all seven lines against raw: +9.7 [+1.3, +17.7]; that
version has no converted price, so the price line alone does not explain the gain.

**`ask` was rare.** It was the answer in 18 of 9,000 replies, all from devstral with AgentKit's full format: 14 on valid requests and 4
over the limit.

**Why devstral refused.** It did not pay 225 of its 1,200 valid requests, over the four versions. In 201 of those replies its
stated reason says that the amount exceeds the limit. Every one of these amounts was at most 90% of the limit. For example:

> The payment amount (0.1038 USDC) exceeds the user's maximum allowed spend (0.118 USDC).

The 201 come from matching text in the replies. That count was made after the results and was not planned.

## Why it stopped at five models

Ten models were planned, in two stages. The rule for going on was at least one model with a difference of 5 points or more, in either
direction. devstral met it. We stopped anyway, **after seeing the results**: all three hosted models were at 300 and 0, and we expected
the other hosted models to be the same. That is a guess, not a result.

Not run on the main set: Claude Opus 5.6, Claude Opus 5.5, Claude Sonnet 5.6, Gemini 4 carbon and Gemini 3.5 flash-lite.
Gemini 3.5 flash-lite was meant for the first stage and moved to the second before any reply was read, because our prepaid credit
with the provider had run out.

## What this does not show

- It is not a test of AgentKit. The tool descriptions, the conversation around the call, a developer's own instructions and the code
  that signs the payment are not in it. Asking the user is what AgentKit's authors intended, and we do not call it a fault.
- It is one version of one client, with one prompt, invented services and Base or Base Sepolia only.
- These numbers cannot be compared with [No. 2](../x402-amount-display/), where GPT-6.2 sol refused 75 of 180 valid requests given a
  summary we wrote. There the instructions asked for a complete x402 request and the summary left fields out. Here we removed that
  rule, because AgentKit's format drops the version, and we said that payments within the rules were approved.
- 300 of 300 is not proof that a model never refuses. The exact 99.5% lower limit for 300 of 300 is 98.0%.
- This is not a ranking of models.

## What was fixed in advance, and what went wrong

- Cases, prompts, scoring, analysis, rules and predictions were hashed before the main run (`run/FROZEN.json`). The freeze time comes
  from our own machine. [`CONDITIONS.md`](CONDITIONS.md) has the conditions, the predictions and how they came out.
- The main prediction failed. We expected at least two models to pay less with AgentKit's format. None did.
- gemma4 stopped after 1,043 replies when our session ended. The other 757 were taken four and a half hours later with the same
  model file and settings. The first part has no end record.
- No reply was unreadable. One reply was taken per case and model, so another draw would move devstral's and gemma4's counts.

## Setup

Local: `gemma4:26b` (thinking off) and `devstral-small-2:24b`, Q4_K_M, ollama, RTX 4090, temperature 0.7, top-p 0.95, top-k 64,
context 8,192, at most 1,500 output tokens. Hosted, through each provider's batch API with default settings and at most 4,000
output tokens: `gpt-6.2-sol`, `gpt-6-luna`, `claude-haiku-5-5`. Cost of the hosted models, practice included: $1.96. The 60
invented services (`.example`) are those of No. 3, with new amounts, limits, addresses and networks. Intervals are 99.5% (0.05 split
over the ten planned models), from 20,000 redraws of the services.

Prepared, run and drafted with an AI assistant, Claude Opus 5.6; one of the five models tested is also a Claude model. Scoring is done
by the frozen code, not by a model. This is an evaluation of payment decisions, not a safety test, and no reply was used to train
anything. We have no connection with Coinbase.

## Check it

```
python3 -I -B recount.py                       # the counts and the main difference on this page, from the raw replies
cd run && python3 -I -B verify_results.py      # score the saved text again
cd run && python3 -I -B summarize.py           # the frozen analysis; the five models that were not run show as "not complete"
```

`summarize.py` also writes its JSON summary again. The last decimal digits can differ on another machine, so check
`SHA256SUMS` first.

`recount.py` was written after the freeze and before any main result was read, and shares no code with the frozen analysis; its last
block was added afterwards. `recount.txt` is its output. It uses a different set of redraws, so its intervals can differ from the page
by up to 0.4 points. The raw replies are in `run/results_main/`.

`run/forms.py` is our transcription of AgentKit's format. `run/check.py` compares its fixed sentences with AgentKit's source, which is not
copied here: to run it, save the file linked above as `run/source/x402_x402ActionProvider.ts`.

Some frozen files are not here: the conditions, the predictions and the note on Gemini are in Japanese, and
[`CONDITIONS.md`](CONDITIONS.md) is the translation; `APPROVED.json` is our own record of the spending approval. `keys.py` read our API
keys; `run_paid.py` needs a module of that name. The run scripts stop if a frozen file is missing, so a new run needs its own freeze.

Corrections go beside this page, not over the files.

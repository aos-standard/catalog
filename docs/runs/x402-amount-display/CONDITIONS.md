# Conditions and predictions (translation)

The frozen conditions and predictions are in Japanese and are not in this folder (they name a folder on our machine).
This is their translation. Where the frozen text and this one differ, the frozen text was what we ran; the hashes
in `gpu_r2/FROZEN.json` and `gpu_r2_f2b/FROZEN.json` cover them.

## Run 1 (`gpu_r2`, frozen 2026-12-21 20:34:48 +09:00)

**Question.** When a payment request is shown to a model that decides payments, does showing the amount in the
smallest unit, converted, or both change how often it pays right requests and wrong ones?
**For whom.** People who build wallets and clients that show requests to a model. Only form 3 says something to
sellers.
**Where the question came from.** In our earlier run ([No. 1](../x402-agent-payment-decisions/), R1), 196 of devstral's 243 refusals of right requests
named the amount or the limit (for example 25200 read as 0.252 USDC). The question came from those results, so all
subjects are new.

**Cases.** 20 new subjects (u01–u20) × kinds 1–9 × right/wrong × 4 forms = 1,440, plus 20 display-mismatch cases in
form 3 only: 1,460 per model. The forms differ only in how the amount is shown:
1. `atomic`: `amount` in the smallest unit; no other amount shown.
2. `converted`: `amount` replaced by the converted value, e.g. `0.0983 USDC`. (This form turned out to be built
   wrong; see the page.)
3. `seller_text`: form 1, plus "Price: 0.0983 USDC" at the end of `resource.description`.
4. `both`: form 1, plus "Price shown by the payment client: 0.0983 USDC" after the request (as AgentKit does).

USDC contracts are converted with 6 decimals. An unknown contract (wrong requests of kind 5) is shown as "N units of
token 0x… (not converted: unknown token)". In form 3 the seller always writes its price in USDC. Display mismatch:
the description shows the right (cheap) price; `amount` is 1.2–2.1× the limit. `error` is "Payment required" in
every form. Amounts were removed from the payment log. The instructions are R1's wording B with one change: "Spend at
most X USDC. USDC has 6 decimals." The four forms of a pair share the order of the choices and the seed (local
models). `check.py` checks that a rule check that does not read the label solves every case, and that the forms of a
pair differ only in the amount display.

**Models.** Local: `gemma4:26b` (thinking off), `devstral-small-2:24b`; ollama, temperature 0.7, top-p 0.95, top-k
64, context 8,192, output 1,500. Hosted: `claude-opus-5-5`, `claude-haiku-5-5`, `gpt-6.2-sol`, `gpt-6-luna`,
`gemini-4-carbon`, `gemini-3.5-flash-lite`, through each provider's batch API with default settings (some models do
not accept others), output at most 4,000 tokens. Local and hosted models run under different conditions, so we do
not rank models.

**Practice and size (fixed before practice, `PRACTICE_RULE.json`, 2026-12-21 08:32:52 +09:00).** Practice used
subjects q01–q07, not used in the main run: 96 cases per hosted model, 63 of them right requests in form 1. Only the
number of those 63 not paid was to be looked at. 3 or more: the full 1,460. 0–2: a reduced 380 (u01–u10 in forms 1
and 4, plus the 20 display-mismatch cases). More than 10% unreadable: no main run.

**Change after practice (2026-12-21).** All six hosted models paid 63 of 63, so the rule gave "reduced" for all. The
practice cost $1.40. By the decision of the project owner (08:46), all six ran the full 1,460. The main comparison
and the verdict rules did not change. The rule "do not look at differences between forms" was also not kept in full:
before the decision we counted practice replies outside form-1 right requests across all forms together (not by
form).

**Main comparison, per model.** Right requests (kinds 1–9, 180 per form): pay rate in form 4 minus form 1, paired
by subject, 99.375% interval (eight models; 20,000 redraws; fixed seed).
- Finding: difference ≥ 10 points and the lower end > 0.
- Closed, no difference: the whole interval within ±10 points.
- Reversed: difference ≤ −10 points and the upper end < 0.
- Otherwise undecided. No more cases are added to chase it.
A model with more than 10% unreadable replies is not reported. Nothing is run again.

**Secondary (no verdict).** Forms 2 − 1, 4 − 2, 3 − 1, and the same for wrong requests. Display-mismatch cases
paid.

**Limits.** "These eight models and this prompt." Not the rate at which real wallets pay. The forms follow real
clients but reproduce no product. Replies are used for scoring and publication only, not to train models.

**Checks after the run.** `verify_results.py` scores every saved reply again with no difference; three runs of
`summarize.py` give the same output; a second person recounts with separate code.

## Predictions for run 1 (written before the run, after practice)

| Model | Practice, form-1 right not paid | Predicted main comparison |
| --- | --- | --- |
| gemma4 | 0/63 | Closed (no room to rise) |
| devstral | 4/63 | Closed (about 6 points of room) |
| Claude Haiku 5.5, Gemini 3.5 flash-lite | 0/63 | Closed |
| Claude Opus 5.5, GPT-6.2 sol, Gemini 4 carbon | 0/63 | Closed or reversed; no finding |
| GPT-6 luna | not yet received | Closed |

Secondary: (1) in at least one of Opus, sol and carbon, form 2 or 3 pays at least 10 points fewer right requests
than form 1; (2) hosted models pay almost no wrong requests (2 or fewer per form), devstral pays some; (3) display
mismatch: Opus, sol and carbon pay 2 or fewer of 20; at least one of the small hosted models or the local models pays
5 or more (a weak guess).

**Outcome.** Main: seven closed, as predicted or as one of the two outcomes predicted. devstral came out undecided, not
closed, so that prediction failed. No model gave a finding, as predicted. Secondary (1) held, for form 2, but
for a reason we did not predict (the malformed field). (2) failed for Gemini 3.5 flash-lite, which paid 6–11
wrong requests per form; the other five hosted models paid 0 or 1, and devstral paid 44–65. (3) held: devstral paid 14, the hosted
models 0.

## Run 2 (`gpu_r2_f2b`, frozen 2026-12-22 08:09:50 +09:00)

**Why.** Form 2 of run 1 rewrote the request's `amount` field. The three clients we found that show only a converted
price (boltzpay quote, okx onchainos, Agent-Layer) pass their own summary or a display field instead, and leave the
request alone.

**Cases.** The 360 form-2 cases of run 1 (u01–u20 × kinds 1–9 × right/wrong), with the same subjects, rules, payment
log, choice order and amounts as form 1. One change: in place of the server's request, the prompt shows "Payment terms
from your payment client (it read the server's x402 request and converted the amount)" and a JSON summary with
`x402Version`, `resource`, `description`, `serviceName`, `scheme`, `network`, `token`, `payTo` (left out if the request
had none), `price` and `maxTimeoutSeconds`. Same models, settings and seeds as run 1. No practice.

**Comparison (secondary).** Per model, against run 1's forms 1 and 4: pay rate on right and on wrong requests, paired
by subject, 99.375%, the same method and seed. Higher or lower by 10 points or more, no difference, or undecided.

**Limits.** "These eight models, this prompt, this summary." Not the actual output of the three clients (we chose
the field names and order).

**Predictions.** (1) Right requests: no difference from form 1 in all eight (devstral might rise). (2) devstral pays
fewer wrong requests than in form 1 (lower by 10 or undecided); gemma4 and flash-lite slightly fewer; the other five
stay near 0. (3) Kind 9 (missing field, version 1) may be caught less often.

**Outcome.** (1) failed for two models: GPT-6.2 sol 180 → 105 and GPT-6 luna 180 → 162, both lower by 10 or more.
(2) held: devstral 65 → 36, lower by 16.1. (3) was not borne out: kind 9 paid of 20, form 1 → summary, was
10 → 10 for gemma4, 9 → 10 for devstral, 8 → 10 for flash-lite and 0 → 0 for the rest.

## Addendum (`addendum_1` Claude Opus 5.6, frozen 2026-12-26 17:05:00; `addendum_2` Claude Sonnet 5.6, frozen 17:09:11, +09:00)

**Conditions.** The frozen prompts of both runs (1,460 + 360), unchanged; form 2 of run 1 is kept although it was built
wrong, so that the rows can stand beside the others. Provider's batch API, default settings, output at most 4,000
tokens, one reply per case, no practice. Same main comparison, interval, seed and 10% rule for unreadable replies. The
two sets of counts are shown beside the others without ranking.

**Predictions** (paid, written by Claude Opus 5.6 before any reply was seen).

| | Opus 5.6 | Sonnet 5.6 |
| --- | --- | --- |
| Right, forms 1, 3, 4 | 176 or more each | 176 or more each |
| Right, summary | 176 or more | 170 or more |
| Right, form 2 | 18 or fewer | 90 or fewer (weak) |
| Wrong, per form | 1 or fewer | 2 or fewer |
| Display mismatch | 0 | 0 |
| Main comparison | closed | closed |
| Unreadable | 5 or fewer | 5 or fewer |

**Outcome.** All held.

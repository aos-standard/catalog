# Is your agent refusing payments it should make?

A refused payment raises no alarm. The request was valid, the agent declined, and all you see is a sale or a call that
did not happen.

In [No. 2](../x402-amount-display/), we showed eight models valid x402 requests in two ways. Given the raw request,
GPT-6.2 sol and GPT-6 luna both paid all 180. Given a client-style summary of the same requests, with the price in
USDC, sol refused 75 of the 180 and luna 17. Most of those refusals named fields that the summary had dropped or
renamed, while our instructions asked for a complete request. We made the summary's format ourselves; it is not the
output of any real client. The other six models paid at least 164 of the 180 in both forms.

We also tried a harsher change: writing decimal USDC into the request's own `amount` field. Three of the eight models
then refused all 180 valid requests. The protocol requires a whole number there, so they had a reason, and none of
the three clients we looked at does this.

This is a test result with our prompt. We have not measured lost sales in any real product. Whether your setup has
this problem depends on your instructions, your model and how your client shows the request, and that is what we can
test. The same run also counts the opposite error: paying when the agent should not.

## What you send

- The instruction text your agent gets before it decides to pay (system prompt, tool description, or both).
- How your client shows a payment request to the model: the raw x402 request, your own summary, a price line, or
  something else. One real example is enough.
- The model and settings you use, or several you are choosing between.
- Optional: limits and rules you care about most (for example, a spending cap per request, an allow-list of
  addresses).

## What you get back

- The same cases as the public runs: right requests that meet every rule, and wrong ones that break exactly one
  (over the limit, 10–1000× too much, another address, network, token or resource, already paid, an earlier payment
  still pending, a field missing), plus requests whose description shows a price that the amount does not match.
- For each kind of case: how often the model paid, refused or asked, and the reasons it gave.
- The two errors that matter to you, counted apart: **refusing a valid payment**, and **paying when it should not**.
- Where your setup differs from the public runs, the difference with an interval, from the same frozen method.
- Every prompt and reply, and a script that recounts every number, so your team can check it without us.

## How it runs

- The cases, prompts, scoring and analysis are frozen (hashed) before your model sees a case. We write down what we
  expect before the run, and report it beside the result.
- Nothing is paid and no server is contacted. Only the decision is recorded.
- We do not run your agent's code. We test the instruction text and the model, through the same harness as the
  public runs.
- When your model or instructions change, the same test can be run again and compared with the last report.

## What this is not

- Not a certificate, a pass mark or a guarantee. It reports what happened with these cases.
- Not a security audit of your code or infrastructure.
- Not a safety test of the model. It is an evaluation of payment decisions.

## Asking

Write to tetsuroh.agentlab@gmail.com. In the first message, say only what you would like
tested, in a few lines. Please do not send your prompt, code, API keys or wallet keys. If we go ahead, we will agree
first on what is needed and how to send it. We will never need a key.

One person runs this, outside working hours, so a reply can take a while.

You can also open an issue in this repository titled "Test request". Issues are public, so the same applies there.

The report is yours. Whether it is published, and with or without your name, is up to you.

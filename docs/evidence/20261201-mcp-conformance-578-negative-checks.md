---
url: https://github.com/modelcontextprotocol/conformance/issues/578#issuecomment-7295073139
api: https://api.github.com/repos/modelcontextprotocol/conformance/issues/comments/7295073139
created_at: 2026-11-30T23:24:05Z
fetched_at: 2026-11-30T23:24:59Z
body_sha256: f0e7f312c60bd6f621f8ea6ac18161f354440ece5f84d633cf0aff082a2f32b3
note: comment body as served by the API, exact bytes below the second rule. First comment in modelcontextprotocol/conformance: 15 of 22 rule removals pass every current check (record at 9201eba)
---
@anurag1504t A data point for the scope questions, from outside. I wrote a minimal authorization server from the MCP authorization page (2025-11-25) and parts of draft-ietf-oauth-v2-1-13 §§2–4. I froze it before reading the checks of `authorization-server-metadata-endpoint` and `authorization-code-grant` at `96a6f94`, and ran a Python transcription of both scenarios against it, with the browser step replaced by the server's own redirect. `FREEZE.txt` lists what I had seen before the freeze, including a grep of the code-grant scenario's setup. Record: [`mcp-authorization-server-cold/`](https://github.com/aos-standard/catalog/tree/9201eba/docs/runs/mcp-authorization-server-cold).

Then I removed one rule of that server at a time. **15 of 22 removals pass every current check.** These include the rules behind six of your eight checks: a `code_verifier` not compared, none required, no `code_challenge` required, a code redeemable twice, a code not bound to its client, a `redirect_uri` not checked or matched by prefix. I did not remove a rule for `error-redirect-state` or `iss-advertised`. I wrote my own versions of `code-replay`, `pkce-wrong-verifier`, `redirect-uri-exact` and `pkce-downgrade`; each passes against the frozen server and fails once its rule is removed. @ryjen's `code-replay` branch targets one of the 15 (I haven't run it).

Three things your list doesn't cover:

1. **#601 makes the current scenario reward a weaker server.** With a client secret configured and `none` in the metadata, the scenario sends `none`. A server that correctly refuses a confidential client without authentication fails. A server that accepts it passes. That stays true until #602 lands.
2. **A wrong `client_secret`** is not checked. It is browser-free: client authentication comes before the grant, so a token request with a bad secret and any `code` should be `invalid_client`. I mean this alongside your point about `code-other-client` being refused with `invalid_client` for the wrong reason, not in place of it.
3. **The OpenID discovery document.** MCP says a server that provides OpenID Connect Discovery MUST include `code_challenge_methods_supported`. The metadata scenario reads only the first well-known URL that answers, so a server whose `openid-configuration` omits it still passes.

On your question 5: the 22 removals are listed one per line in `reader/mutants.py`, as source changes to a ~250-line server. They could serve as a ready list of deliberately broken behaviours for a TypeScript fixture, if that helps. It is CC0, so take whatever is useful.

Disclosure: assisted by AI (Claude). I ran the server, the transcription and the removals myself.

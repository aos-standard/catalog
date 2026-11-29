# MCP conformance, authorization-server scenarios at `96a6f94`: what the success path does not check

`modelcontextprotocol/conformance` has two authorization-server scenarios: `authorization-server-metadata-endpoint`
and `authorization-code-grant`. (`dpop` is a third scenario, left for a later run.) This record checks them from the
outside. A minimal authorization server was written from the MCP authorization page (2025-11-25) and
draft-ietf-oauth-v2-1-13 §§2–4. It was frozen before the scenarios' checks were read, and the two scenarios were then
transcribed as executable checks and run against it. The browser step is replaced by the server's own redirect,
because it auto-consents. No TypeScript was run. `FREEZE.txt` lists what was read before the freeze, including a grep
of the scenario's interaction setup.

## Result

| Check | Frozen AS |
| --- | --- |
| `authorization-server-metadata` | SUCCESS |
| `authorization-server-metadata-cimd` | WARNING (this AS does not support Client ID Metadata Documents) |
| `authorization-code-grant`, public client | SUCCESS |
| `authorization-code-grant`, confidential client | **FAILURE**: the scenario sends `none` because the metadata lists it next to the secret methods, and the AS correctly refuses a confidential client without authentication. This is #601, with the fix in #602. |

## What the scenarios do not check: one rule removed at a time

`reader/mutants.py` changes one rule of the frozen AS and reruns the transcribed checks. **7 of 22 mutants are
caught.** These are the 15 that every check still passes:

- **PKCE:** the `code_verifier` not compared with the challenge; no `code_verifier` required; no `code_challenge`
  required at the authorization endpoint; `plain` accepted.
- **Codes:** a code redeemable twice; a code not bound to its client; a code that never expires.
- **Redirect URIs:** not checked at all; matched by prefix; not compared at the token endpoint.
- **Errors and requests:** an unknown `client_id` answered with a redirect; repeated parameters accepted; a JSON body
  accepted at the token endpoint.
- **Clients:** a wrong `client_secret` accepted.
- **Discovery:** an OpenID discovery document without `code_challenge_methods_supported` (the scenario reads only the
  first well-known URL that answers).

One mutant is caught in the wrong direction. **An AS that accepts a confidential client with no authentication turns
the confidential-client case from FAILURE to SUCCESS**, because of #601. Until #602 lands, the scenario rewards that
behaviour.

The scenario description already lists only success-path requirements. #578 (open) proposes the negative checks for
the code grant: `code-replay`, `pkce-wrong-verifier`, `pkce-missing-verifier`, `pkce-downgrade`,
`code-other-client`, `redirect-uri-exact`, `error-redirect-state` and `iss-advertised`.

## Proposed checks (6)

`proposed/proposed_checks.json`, from `reader/proposed.py`. Each one passes against the frozen AS and fails against
the AS without the named rule (**6/6**).

| Check | Rule (text) | Overlaps #578 |
| --- | --- | --- |
| a code reused after a successful exchange is `invalid_grant` | OAuth 2.1 §4.1.3 | `code-replay` |
| a `code_verifier` that does not match is `invalid_grant` | OAuth 2.1 §4.1.3 | `pkce-wrong-verifier` |
| an unregistered `redirect_uri` is not redirected to | OAuth 2.1 §2.3.1, §4.1.2.1; MCP "Open Redirection" | `redirect-uri-exact` |
| an authorization request without `code_challenge` gets no code | OAuth 2.1 §4.1.2.1 | `pkce-downgrade` |
| an OpenID discovery document, if served, advertises `S256` | MCP 2025-11-25, "Authorization Code Protection" | **not in #578** |
| a wrong `client_secret` is `invalid_client` | OAuth 2.1 §3.2.1, §3.2.4 | **not in #578** |

## Reproduce

```
python3 -I -B reader/smoke.py reader/mcp_as_v1.py
python3 -I -B reader/scenarios.py reader/mcp_as_v1.py run.json
python3 -I -B reader/mutants.py reader/mcp_as_v1.py mutants.json
python3 -I -B reader/proposed.py reader/mcp_as_v1.py proposed.json
```

You need Python 3 and the standard library only. The state, PKCE values and tokens are random, so the output files
differ between runs. The statuses do not.

## Limits

The checks were transcribed by the same author who wrote the AS, from the scenario source. The real harness talks to
a live server through a browser login, and this run replaces that step. RFC 8414, RFC 8707 and RFC 7591 were not
read. CC0.

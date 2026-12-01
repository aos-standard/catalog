# MCP conformance, the authorization-server DPoP scenario at `96a6f94`: what it does not check, with and without #525

`modelcontextprotocol/conformance` has a `dpop` scenario for authorization servers (SEP-1932, RFC 9449). This record
checks it from the outside. A DPoP authorization server was written from the MCP DPoP extension and the source of
draft-ietf-oauth-dpop-16, the draft that became RFC 9449. The RFC text itself was not fetched. The server extends the
one frozen for [`mcp-authorization-server-cold`](../mcp-authorization-server-cold/). It was frozen before any line of
`dpop.ts` was read, and the scenario was then transcribed to Python. PR #525 (open, head `ff169cc`) adds negative
probes to this scenario, so its probes were transcribed too. The browser step is the server's own redirect. No
TypeScript was run. `FREEZE.txt` lists what was seen before the freeze: comments on #602, and the titles of nine DPoP
PRs and issues.

## Result

The frozen server was scored once, as a public client. Every check is SUCCESS, with the nonce off and with it
required: the 3 checks on main (`sep-1932-as-metadata-alg-values`, `-no-none-alg`, `-token-binding`), and those #525
adds: the two invalid-proof probes, and the three nonce checks when a nonce is required.

## One rule removed at a time

`reader/mutants.py` changes one rule of the frozen server and reruns the checks with the nonce off and with it
required. This table counts 24 rules and takes the stronger of the two results. (The script has a 25th change, a server
that stops requiring a nonce. It is left out because requiring one is a MAY.)

| Checks | FAILURE | WARNING | SKIPPED | nothing changes |
| --- | --- | --- | --- | --- |
| main at `96a6f94` | 4 | 0 | 2 | **18** |
| main and #525 at `ff169cc` | 9 | 1 | 1 | **13** |

On main, no check sends an invalid proof. A server that never verifies the proof's signature passes. #525 changes
that: with the nonce off, a missing signature check and a missing `htu` check are both FAILURE. The SKIPPED result
under #525 is a server that doesn't advertise DPoP, which the scenario skips by design.

These 13 pass both:

- **Proof checks (10), not covered by either:** `typ`; a private key in `jwk`; `htm`; `htu` compared by host only; `htu`
  compared by path only; a missing `iat`; a missing `jti`; an old `iat`; a future `iat`; more than one `DPoP` header.
  #525's `htu` probe changes the host and the path together, so a server that compares only one of them still rejects
  it.
- **Already known (3):** `dpop_jkt` enforcement (#549). Refresh-token binding and `dpop_bound_access_tokens`, which
  `sep-1932.yaml` lists as excluded, with reasons.

The closed issue #370 lists `typ`, `jwk` without a private key, `htm`, `htu`, `jti` and the `iat` window as in scope
for the authorization server. The MCP-server scenario in #395 describes many of the same proof defects for the other role.
In the threads read for this record (#370, #395, #396, #525, #549; keyword search of comments and reviews), nobody
proposes these ten for the authorization server.

## Proposed checks (10)

`proposed/proposed_checks.json`, from `reader/proposed.py`. Each one is rejected with `invalid_dpop_proof` by the
frozen server, and gets a token from the server without the named rule (**10/10**). The first eight rows were run with the nonce
off and required. When it is required, the probe carries the server's nonce.

| Probe | Rule (RFC 9449, numbered as in draft-16) |
| --- | --- |
| `typ` is `JWT` | 4.3 (4), 11.5 |
| `jwk` contains the private key | 4.3 (7) |
| `htm` is `GET` | 4.3 (8) |
| `htu` on the same host, another path | 4.3 (9) |
| `htu` on another host, the same path | 4.3 (9) |
| no `jti` | 4.3 (3) |
| no `iat` | 4.3 (3) |
| two `DPoP` headers | 4.3 (1) |
| `iat` one day old | 4.3 (11), 11.1 |
| `iat` one day ahead | 4.3 (11), 11.1 |

The two `iat` age probes were run only with the nonce off. With a nonce, a server may use the nonce's time instead of
`iat`. The "±5 minutes" in the MCP text is for MCP servers. For an authorization server the text says only "a limited time".
One day is an arbitrary value, chosen to be far outside "seconds or minutes".

## The invalid-proof probes in #525 carry no nonce (already reported)

**PieterKas (2026-10-05) and tnorimat (2026-10-06) reported this in review on #525, before this run**
([PieterKas](https://github.com/modelcontextprotocol/conformance/pull/525#discussion_r4183636293),
[tnorimat](https://github.com/modelcontextprotocol/conformance/pull/525#discussion_r4196597879)). I noticed it while
reading the probes and found their comments afterwards. This is an independent reproduction, not a new finding. With a
nonce required:

| Server | Probe | No nonce (`ff169cc`) | With the server's nonce |
| --- | --- | --- | --- |
| conforming, checks the nonce first | either | WARNING | SUCCESS |
| no signature check | tampered signature | WARNING | **FAILURE** |
| no `htu` check | wrong `htu` | WARNING | **FAILURE** |

Both reviewers propose putting the nonce in the probes. In this run that separates the conforming server from the
broken ones.

## Reproduce

```
python3 -I -B reader/smoke.py reader/mcp_dpop_as_v1.py
python3 -I -B reader/scenarios.py reader/mcp_dpop_as_v1.py run.json
python3 -I -B reader/mutants.py reader/mcp_dpop_as_v1.py mutants.json
python3 -I -B reader/proposed.py reader/mcp_dpop_as_v1.py proposed.json
```

You need Python 3 and `cryptography` (3.4.8 was used). Keys, codes and tokens are random. The statuses do not change.

## Limits

- The same author wrote the server and transcribed the checks. The base server's author had read the metadata and
  code-grant scenarios for the earlier record.
- Titles read before the freeze named `dpop_jkt` and refresh binding. Both are also in the text.
- Only ES256, RS256 and PS256 are transcribed, and the scored flow uses ES256. The harness supports more.
- The confidential-client case is not run (#601, #602).
- A removed rule shows what the checks can tell apart in this one server. It says nothing about any real server.
- `build_as.py`, listed in `FREEZE.txt`, only assembled the server file from its base. It is not published because it
  contains local paths.

CC0.

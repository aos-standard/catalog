# A2A TCK cold run — JSON-RPC binding, a2a-tck 5e6f37c (2026-12-03/04)

A server written from the A2A v1.0.1 text, frozen before any TCK check was read. The TCK checks that apply to it are
transcribed into Python and run in-process, then run again against one-rule mutants of the frozen server. The TCK's own
code was not run. This measures the TCK against my reading of the spec; it is not an independent conformance result.

## What was run

- **Server:** `reader/a2a_sut_v1.py` (sha256 `0b6045b6…f85a`), JSON-RPC only, written from A2A v1.0.1 (`3303592`)
  and the TCK's `docs/SUT_REQUIREMENTS.md` and `scenarios/*.feature`. Frozen 2026-12-03T12:28:19Z, before any TCK
  check, test or result was read. What had and had not been read is in `FREEZE.txt`. `reader/smoke.py` was written
  with it.
- **Checks:** `reader/tck_checks.py`, a transcription of the TCK checks that apply to a JSON-RPC-only agent: the
  generic MUST/SHOULD/MAY runner over `core_operations`, and test_task_lifecycle, test_task_history,
  test_error_handling (JSON-RPC), jsonrpc/test_error_codes, jsonrpc/test_error_info, test_data_model, test_artifacts,
  test_transport_behavior (JSON-RPC classes), agent_card/test_agent_card and test_agent_card_caching. Streaming,
  push, extended card and card signing are out of scope (the server declares them unsupported). Schema checks use
  jsonschema 4.25.1 against the TCK's own `specification/a2a.json` at 5e6f37c (sha256 `ba4b702b…d8dd`), as the TCK
  does. That file is not copied here; fetch it from a2a-tck at 5e6f37c into `src/specification/a2a.json`.
- **Mutants:** `reader/mutants.py`, each removing one rule of the spec by an exact text replacement of the frozen
  server. `reader/run_mutants.py` first checks with a probe of its own that each mutant breaks its rule and that the
  probe does not fire on the frozen server, then scores it. "Caught" means a check goes from PASS to FAIL, XFAIL or
  ERROR. PASS to SKIP is listed separately.

## Frozen server — `runs/tck_checks_v1.json`

| transport | result |
|---|---|
| request to the interface URL, camelCase keys | 78 PASS / 11 SKIP / 0 FAIL |
| as the TCK sends it (`<url>/`, snake_case keys) | 60 ERROR / 20 PASS / 9 SKIP: the 404 on `<url>/` (#263) ends each test in `response.json()` |

SKIPs in the first mode: streaming (3), CORE-CAP-004 (no required extension declared), CARD-EXT-001/002,
BIND-CUSTOM-001, CARD-CACHE-003, SSE-002/content_type (the server answers 415), and CORE-HIST-005/006. The last two
are my own misreading (S1), not the TCK: on a second `tck-input-required` message the server completes the task,
while the feature says it should ask for input again. The frozen server is not changed for it.

## Mutants — `runs/mutants_v1_public.json`

This is a public copy. The five ListTasks mutants of the frozen run are held for a separate report. `mutants.py` and
`run_mutants.py` here are the frozen files with those five entries and their probe removed, and nothing else
(frozen sha256: `mutants.py` `35b48768…5a3a`, `run_mutants.py` `56d36c09…2cb3`). The public copy was rerun on
2026-12-07; its baseline and every row match the frozen run field for field.

Controls (8): all caught. Rule mutants shown here (19): 5 caught, 14 not.

| mutant (rule removed) | caught by |
|---|---|
| send_empty_result: SendMessage result `{}` (3.1.1) | CORE-MULTI-001a (contextId), artifacts ×4. **Not** CORE-SEND-001 |
| send_task_and_message: both oneof members (3.1.1) | — |
| task_without_id: Task has no id (3.4.2) | — (10 lifecycle/history checks PASS→SKIP) |
| task_without_status: Task has no status (DM-TASK-001) | — (lifecycle/history PASS→SKIP) |
| agent_message_without_role_parts (DM-MSG-001) | — |
| agent_part_two_contents: text and data in one Part (DM-PART-001) | — |
| artifact_without_id (DM-ART-001) | artifacts ×4 |
| card_skill_missing_fields: AgentSkill with id only | — |
| card_interface_no_version: AgentInterface without protocolVersion | — |
| blocking_returns_working: default call returns WORKING (3.2.2) | artifacts ×4 (no artifacts yet). Not EXECUTION-MODE-001 |
| nonblocking_waits: returnImmediately ignored (3.2.2) | — |
| context_id_replaced: client contextId replaced (3.4.1) | — |
| followup_context_changed: taskId-only follow-up moves to a new context (3.4.3) | — |
| terminal_send_wrong_code: -32602 instead of -32004 (3.1.1) | — |
| cancel_keeps_state: CancelTask leaves the state (3.1.5) | — |
| errorinfo_wrong_reason: TaskNotFound with reason UNSUPPORTED_OPERATION (9.5) | — |
| response_id_not_echoed: JSON-RPC response id always 0 | — |
| state_lowercase (5.5) | schema enum (7 generic checks) |
| snake_case_context_id (5.5) | DM-SERIAL-001, CORE-MULTI-001a |

## Why, as read from the TCK sources

1. `specification/a2a.json` has no `required` keyword and no `oneOf` in any of its 47 definitions. The proto it is
   generated from has 61 `field_behavior = REQUIRED` fields and 5 oneofs. The checks that rely on the schema
   (CORE-SEND-001, CORE-MULTI-003, DM-TASK-001, DM-MSG-001, DM-PART-001, DM-ART-001, DM-SERIAL-004, CARD-PROTO-002)
   therefore accept missing required fields, and responses with both or neither oneof member. test_data_model's
   docstring says one schema run covers these. Backlog TASK-1.6 (Done) asked for "oneof → oneOf". The bundle calls
   itself "Non-normative".
2. Some dedicated checks look at less than their requirement: MULTI-005 (success only), CANCEL-001 (task id only),
   SEND-002 (any error), JSON-RPC ErrorInfo (`validate_error_info` supports `expected_reason`, but no caller passes
   it), and the envelope check (`id` present, not compared with the request's).

## Already reported upstream

#242, #264/#269 (snake_case params), #263/#262 (URL + "/"), #202 (MULTI-002a inverse), #206 (any-error class),
#216 (Content-Type vs ContentTypeNotSupported), #267 (reused messageId), #234 (xfail vs exit code). #241 proposes
SDK fault injection, a related method.

## Reproduce

Python 3.10+ and jsonschema 4.25.1, with `src/specification/a2a.json` from a2a-tck 5e6f37c:

```
cd reader
python3 -I -B tck_checks.py --json ../runs/tck_checks_v1.json     # both transport modes
python3 -I -B mutants.py                                          # writes ../runs/mutants/
python3 -I -B run_mutants.py --json ../runs/mutants_v1_public.json
```

Hashes: `SHA256SUMS.txt`. Upstream pins: `upstream_pins.txt`.

Disclosure: the server, the transcription and this record were written with AI assistance (Claude). I ran them and
remain responsible for what is claimed here.

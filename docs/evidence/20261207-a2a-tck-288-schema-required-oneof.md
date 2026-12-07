---
url: https://github.com/a2aproject/a2a-tck/issues/288
api: https://api.github.com/repos/a2aproject/a2a-tck/issues/288
created_at: 2026-12-07T08:00:24Z
fetched_at: 2026-12-07T08:00:39Z
body_sha256: 8c663b6d81678c06aa148ad71f5b87d686be2ef8a8f29e540792d55738dc5e35
note: a2a-tck issue: a2a.json has no required/oneOf; run record docs/runs/a2a-tck-cold (0b5ae46)
---
`specification/a2a.json` at 5e6f37c has no `required` keyword and no `oneOf` in any of its 47 definitions. The proto it is generated from, `specification/a2a.proto`, has 61 fields marked `(google.api.field_behavior) = REQUIRED` and 5 `oneof`s. Examples include `Task.id`, `Task.status`, `Message.message_id/role/parts`, `Artifact.artifact_id/parts`, the four `ListTasksResponse` fields, `AgentInterface.url/protocol_binding/protocol_version`, `Part.content` and `SendMessageResponse.payload`. Backlog TASK-1.6 (Done) asked for the schema to "match proto semantics exactly (oneof → oneOf, …)".

Several checks rely on that schema alone:
- CORE-SEND-001 and CORE-MULTI-003 in the generic runner;
- DM-TASK-001, DM-MSG-001, DM-PART-001, DM-ART-001 and DM-SERIAL-004 in `test_data_model` (its class docstring says one schema run covers their required fields and oneof);
- CARD-PROTO-002.

So these requirements pass for responses that break them.

**How I measured it.** I wrote a JSON-RPC-only server from the v1.0.1 text and the TCK's SUT_REQUIREMENTS, and froze it before reading any TCK check. Then I transcribed the TCK checks that apply to it into Python, without running the TCK's code, and ran them in-process. The frozen server scores 78 PASS, 11 SKIP and 0 FAIL, with requests sent to the interface URL in camelCase (#263 and #264 aside). Then I removed one rule at a time. With each of these, every one of the checks above still passes:

| change to the frozen server | result |
|---|---|
| `Task` without `status` | all PASS; lifecycle/history checks turn into SKIPs |
| `Task` without `id` | all PASS; lifecycle/history checks turn into SKIPs |
| agent `Message` without `role` and `parts` | all PASS |
| `Part` with both `text` and `data` | all PASS (`get_part_type` returns the first key set) |
| `SendMessage` result with both `task` and `message` | all PASS |
| `SendMessage` result `{}` | CORE-SEND-001 PASS; caught only by CORE-MULTI-001a's contextId check and the artifact tests |
| `AgentSkill` with only `id` / `AgentInterface` without `protocolVersion` | CARD-STRUCT-001 and CARD-PROTO-002 PASS |

Controls behave as expected. A lowercase enum fails the schema. A snake_case key fails DM-SERIAL-001. A missing top-level card field fails CARD-STRUCT-001's hand-written list.

**Suggestion.** Either emit `required` from `field_behavior = REQUIRED` and `oneOf` from proto oneofs when generating `a2a.json`, or validate JSON responses against the proto descriptors (the gRPC side already has `ProtoSchemaValidator`). Repeated REQUIRED fields such as `parts` would also need `minItems: 1`, if that reading is intended. The removals above could serve as negative fixtures.

If leaving them out is deliberate, saying so would settle it too. In #141 (the pre-1.0 suite) the four `ListTasksResponse` fields were asserted directly, and @jmesnil noted that might be more restrictive than the spec mandates. A line in the schema's description, or in `test_data_model`'s docstring, saying which REQUIRED fields the TCK does not enforce would make the compatibility report read correctly. I haven't checked why the generator drops them. #241 proposes a related check using deliberate SDK faults. This one uses a server written from the spec text instead.

Run record: https://github.com/aos-standard/catalog/tree/0b5ae46/docs/runs/a2a-tck-cold

Disclosure: assisted by AI (Claude). I wrote the server and the transcription, so this measures the TCK against my reading of the spec. It is not an independent conformance result.

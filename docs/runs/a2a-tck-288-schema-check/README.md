# a2a-tck#288: which of #293's cases a regenerated schema would catch

[a2aproject/a2a-tck#288](https://github.com/a2aproject/a2a-tck/issues/288) reports that `specification/a2a.json` has
no `required` and no `oneOf`. [#293](https://github.com/a2aproject/a2a-tck/pull/293) adds these rules at load time.
The question in #288 was which of #293's rules a regenerated schema would make unnecessary.

`check288.py` builds three versions of the schema from `a2a.json` and `a2a.proto` on main, and validates twelve
objects against each with `jsonschema` (Draft 2020-12):

- **A**: our transcription of `addOneOfConstraints` in protoc-gen-jsonschema v0.7.0. Each oneof gets one branch per
  member and a "no member set" branch, because no oneof in `a2a.proto` has `(buf.validate.oneof).required`.
- **B**: A, plus part 2 of the fix proposed in #288. Fields with `field_behavior = REQUIRED` outside oneofs go into
  `required`, and repeated REQUIRED fields get `minItems: 1`.
- **C**: B, with "exactly one member" for `Part.content` and `SendMessageResponse.payload`, as #293 does.

## Result

| Case | today | A | B | C | #293 expects |
| --- | --- | --- | --- | --- | --- |
| valid Task, Message, result with a task (3 cases) | pass | pass | pass | pass | pass |
| Part with `text` and `data` | pass | **fail** | fail | fail | fail |
| result with `task` and `message` | pass | **fail** | fail | fail | fail |
| Task without `id` | pass | pass | **fail** | fail | fail |
| Task without `status` | pass | pass | **fail** | fail | fail |
| Message with `parts: []` | pass | pass | **fail** | fail | fail |
| Message with `parts: []` inside a Task's status, in a result | pass | pass | **fail** | fail | fail |
| empty result `{}` | pass | pass | pass | **fail** | fail |
| Part with no content | pass | pass | pass | **fail** | fail |
| Part `{"data": null}` | pass | pass | pass | pass | pass |

With both parts of the fix (B), every case that #293 expects to fail does fail, except the empty result and a Part
with no content. Those two need "exactly one member" (C). The generator can't produce that from `a2a.proto`, so it
would stay in #293 or become an explicit rule in the post-generation step.

## Reproduce

Fetch the three upstream files in `upstream_pins.txt` into `src/` (`a2a.json`, `a2a.proto`, and the generator source
as `jsonschema_v070.go`, which is only read, not used), then run `python3 -E -B check288.py`. It needs `jsonschema`
and `referencing`.

## Limits

The generator and the TCK were not run. A, B and C are our transcriptions, and the objects are ours, written from the
descriptions in #293; its tests were not read. Only the twelve objects above were checked. CC0.

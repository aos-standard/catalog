---
url: https://github.com/a2aproject/a2a-tck/issues/288#issuecomment-7841855400
api: https://api.github.com/repos/a2aproject/a2a-tck/issues/comments/7841855400
created_at: 2026-12-18T13:31:32Z
fetched_at: 2026-12-18T13:32:42Z
body_sha256: a50cc8d0423c845e2555a4edb5e3c4c083b58fee1744e65fb7b3057a841f4b3f
note: a2a-tck #288 follow-up: generator ignores field_behavior; v0.7.0 oneOf; offer PR
---
@jmesnil a follow-up with where the gap comes from, and a fix I can send as a PR if you want one.

`scripts/proto_to_json_schema.sh` uses `protoc-gen-jsonschema` from bufbuild/protoschema-plugins. I read its generator source (`internal/protoschema/jsonschema/jsonschema.go`); I have not run it.

- **`required`.** The generator adds a field to `required` only when `(buf.validate.field).required` is set, or in strict mode. It never reads `google.api.field_behavior`. `a2a.proto` marks its 61 required fields with `field_behavior = REQUIRED` and has no `buf.validate` annotations, so no `required` can come out. That is true of v0.5.2 and of the current v0.7.0.
- **`oneOf`.** Up to v0.6.0 the generator emits nothing for a oneof. v0.7.0 (released 2026-12-17, "Improvement for oneof support", bufbuild/protoschema-plugins#94) adds an `allOf` with one `oneOf` per proto oneof, so at most one member can be set. A oneof without `(buf.validate.oneof).required` also gets a branch for "no member set".

So a fix has two parts:

1. Regenerate `a2a.json` with v0.7.0. That should catch `Part` with both `text` and `data`, and a `SendMessage` result with both `task` and `message`. It will not catch an empty `{}` result, because the proto doesn't mark that oneof as required in a form the generator reads.
2. Add a small step after generation that reads `field_behavior = REQUIRED` from the proto descriptors (`protoc --descriptor_set_out --include_imports`) and adds those fields to each definition's `required`. Whether repeated REQUIRED fields such as `parts` should also get `minItems: 1` is a reading question for you. I would leave it out unless you say otherwise.

The removals in the table above would then serve as test cases: each one should fail the schema after the change and pass before it.

If this is the direction you want, I'll open a PR with both parts and the regenerated `a2a.json`. If the TCK should stay lenient on purpose, a line saying so would close this.

Disclosure: assisted by AI (Claude). I read the generator source myself and remain responsible for what is claimed here.

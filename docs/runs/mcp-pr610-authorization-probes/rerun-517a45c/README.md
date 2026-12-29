# MCP conformance #610 at `517a45c`: rerun of the transcription

[modelcontextprotocol/conformance#610](https://github.com/modelcontextprotocol/conformance/pull/610) was run here at `25c0430`
([the first record](../README.md)). After that record its author narrowed what `pkce-downgrade` claims (`d8b658d`) and merged
main (`517a45c`). This is the rerun of 2026-12-22. No TypeScript was run, and the pull request's test files were not read.

## Result

**Every status is the same as on 2026-12-01.** `run610.json` and `followup610.json` are byte-identical to the ones in `../runs/`.

- **The status logic did not change.** In the two non-test files, `d8b658d` changes descriptions, the header comment and the
  details: when a code is issued, a `notChecked` entry says that public-client enforcement was not checked.
- **The merge does not reach the three checks.** Of the files they import, only `src/types.ts` changed, in how spec
  versions are declared.

The transcription in `../reader/` does not write `notChecked`, so the places where it would appear were read from the
runs: wherever `pkce-downgrade` got a code.

| Server | Public client | Confidential client |
| --- | --- | --- |
| removal "`code_challenge` not required" | SUCCESS, with the note | Not testable, with the note |
| removal "code issued, and any `code_verifier` accepted" | FAILURE, with the note | Not testable, with the note |
| follow-up: PKCE optional for every client | SUCCESS, with the note | with the note |
| follow-up: PKCE optional for confidential clients only | SUCCESS, no code, no note | with the note |
| follow-up: any verifier accepted when there was no challenge | FAILURE, with the note | with the note |

The other 29 removals and the unchanged server issue no code to a request without a `code_challenge`, so they get no note.

The first record pointed out that a server can issue a code to a public client without a `code_challenge` and still pass. It
still passes. The check now says that it did not look at this.

## Reproduce

Run the three commands in the [first record](../README.md#reproduce) and compare the output with the two JSON files here.
`upstream_517a45c.sha256` has the hashes of the two pull request files that were read.

## Limits

The same author wrote the server, the removals and the transcription. The note was read from the source, not seen in a run of
the harness. The results are for head `517a45c` only. CC0.

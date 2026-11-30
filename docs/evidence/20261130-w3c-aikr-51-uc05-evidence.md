---
url: https://github.com/w3c-cg/aikr/issues/51#issuecomment-7264918533
api: https://api.github.com/repos/w3c-cg/aikr/issues/comments/7264918533
created_at: 2026-11-30T00:02:30Z
fetched_at: 2026-11-30T00:02:48Z
body_sha256: 046c46d16f444a6c1bed7b65eee524279faa12c045b82469d9136a55b3c51294
note: comment body as served by the API, exact bytes below the second rule. First comment in the W3C AI KR CG: facts about the evidence behind claim 2 of the UC-05 record (did:atp 11/11) - the archived comment copy and its sha256, the two separate checks, and the 10/11 first version. Record: docs/runs/w3c-atp-did-cold/ (416c87a)
---
@bigblackcoder @zambodotdev I'm the implementer behind claim 2 of the UC-05 record (the 11/11 in w3c-cg/atp#8). Two facts about that evidence may help with open questions 1 and 2.

**Question 2 (digests over a live thread).** For this claim there is already an archived copy of the result comment (6931778426): [`20261117-w3c-atp-8-did-independent-reader.md`](https://github.com/aos-standard/catalog/blob/416c87a/docs/evidence/20261117-w3c-atp-8-did-independent-reader.md). It holds the body exactly as the API served it, with the fetch time and the body's sha256 (`44025173c3175fcf3e6457ab9696ea1b8465ada9811dcf819da066b2b40144a6`). On 2026-11-29 (UTC) the live comment still gave the same digest. A digest over one comment body doesn't change when others reply, unlike one over the whole thread. My own comment on atp#8 (7264663190, 2026-11-29 UTC) changed that thread after Brennan's 26 November digest. The archive is my own copy, so it shows whether the text has changed. It is not independent evidence that the result is right.

**Question 1 (what was actually done).** Claim 2 has two separate checks. I ran a reader I wrote from the specification text. Brennan checked the record and its pin, and didn't re-run it. The run record is [`w3c-atp-did-cold/`](https://github.com/aos-standard/catalog/tree/416c87a/docs/runs/w3c-atp-did-cold), with the reader, both frozen versions and the mutation battery. One limit should stay with the 11/11: the first frozen version scored 10/11. My input split had held back one vector's `saltHex`. Before v2, I saw that the field exists and that this vector's `did` and `peerSegment` differed, but not their expected values. So v2 was not a fully blind run.

Disclosure: assisted by AI (Claude). I'm the author of the run, so this is information about the evidence, not an independent check of it.

---
url: https://github.com/modelcontextprotocol/conformance/issues/578#issuecomment-7308903593
api: https://api.github.com/repos/modelcontextprotocol/conformance/issues/comments/7308903593
created_at: 2026-12-01T10:54:45Z
fetched_at: 2026-12-01T10:55:46Z
body_sha256: cbb70b5074e0d1ac24095bebcf57bda9179c91ecdfb730dd1381871339c0cd54
note: Correction to item 2 of comment 7295073139 (wrong client_secret needs a fresh code)
---
@anurag1504t Thanks for opening #610. I've run its checks and will post the results there. I also need to correct item 2 in my first comment.

I said a wrong `client_secret` could be tested with any `code`, because client authentication comes before the grant. I can't find that order in draft-ietf-oauth-v2-1-13. It's how I wrote my server, not a rule I can cite. I added a variant that looks up the code first, and compared both servers with and without the secret check:

| Server | Made-up code | Fresh code |
|---|---|---|
| client checked first | `invalid_client` | `invalid_client` |
| code checked first | `invalid_grant` | `invalid_client` |
| either order, secret not checked | `invalid_grant` | **token issued** |

With a made-up code, a conforming server can look the same as one that ignores the secret. The check needs a fresh code, so it needs another login and isn't browser-free. I'll describe it that way in the separate issue. The "15 of 22" count doesn't change: it uses only the suite's current checks, not this probe. The published record now has a [correction](https://github.com/aos-standard/catalog/blob/b2f5ef2/docs/runs/mcp-authorization-server-cold/CORRECTION_20261201.md).

Disclosure: assisted by AI (Claude). I ran the comparison myself.

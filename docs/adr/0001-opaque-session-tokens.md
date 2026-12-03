# ADR-0001: Opaque session tokens

Date: 2026-12-03
Status: Accepted (engineer decision; the "how" is ours)
Story: SB-E01-106 (GitHub #45). SRS: FR-AUTH-04, 05, 08.

## Context
After a correct OTP the user needs a login pass. PO rule: suspension MUST revoke all sessions immediately (SRS line 1118, FR-AUTH-05). A signed JWT cannot be cancelled before its printed expiry unless the server also reads a session row. We are one Django process with one database, and FR-AUTH-05 needs a session row per device anyway.

## Options
| Option | Immediate revoke everywhere | Library and key | Verdict |
|---|---|---|---|
| A. Plain JWT, no lookup | No | PyJWT + signing key | Rejected: breaks "immediately" |
| B. Short JWT, lookup only on risky actions | No, gap up to the token life | PyJWT + signing key | Rejected: weakens the PO rule, a forgotten endpoint stays open |
| C. JWT with session id, lookup on every request | Yes | PyJWT + signing key | Valid, but the JWT is only an envelope |
| D. Opaque random token, session row, lookup on every request | Yes | None | Chosen |
| E. Redis cache in front of the lookup | Only if revoke clears the cache | Redis | Not now, only if a measurement shows the DB is slow |

## Decision
Option D: opaque random tokens, only their hash stored, one session row checked on every protected request.

## Reasons
- Same instant revoke as C, with no JWT library and no signing key to get wrong.
- A database leak gives hashes, not working tokens.
- Token reading sits in one function, authenticate(token) (task T4), so a later switch to JWT changes one place.

## Consequences
- Every protected request reads one session row and the account status. The cost is not measured yet; a task measures it against p95 <= 550 ms.
- No standard token format: other services could not verify tokens without calling accounts. We have none today.
- Lifetimes are settings, not SRS rules: access 15 min, refresh up to 30 days (the SRS says "e.g."). Admin idle 30 min is set in SB-E01-107.
- Refresh tokens are single-use and rotated; reuse of an old one revokes the session (T5).

## When to revisit
- Separate services must verify tokens without calling accounts.
- A measurement shows the lookup breaks the latency target (then consider option E, with a fallback to the DB).

Old ADRs are never edited. A changed decision gets a new dated ADR that says "supersedes ADR-0001".

---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0111
---

# ADR-0040: Report errors exactly as PostgreSQL does

## Context and problem

Applications are meant to connect to Tenax as if it were PostgreSQL. A PostgreSQL error has a message, a five-character code called
*SQLSTATE*, often extra lines called `DETAIL` and `HINT`, and sometimes a position in the statement. PostgreSQL's own tests expect
these texts. How close must Tenax's errors be to PostgreSQL's?

## Considered options

* **Exactly as PostgreSQL:** the same message, `DETAIL`, `HINT`, position and SQLSTATE

No other options were written down.

## Decision

We chose **exactly PostgreSQL's errors**, because Tenax's goal is to behave like PostgreSQL, errors included.

* The message texts, `DETAIL`, `HINT`, positions and SQLSTATE codes are copied from the source of the pinned PostgreSQL version
  ([ADR-0065](0065-postgresql-18-6.md)).
* All error values are built in one central place, not where each error happens to occur.
* For a parse error, the parser library `libpg_query` returns only the message and the position. It drops the SQLSTATE, `DETAIL`, `HINT` and
  notices (warnings that do not stop a statement). Tenax plans to recover them with a small patch or with C code that calls the parser's
  internals.

The details are in [postgres-compatibility.md](../postgres-compatibility.md#errors).

### Consequences

* Good, because an application that checks an error code or text behaves the same on Tenax.
* Good, because PostgreSQL's tests, which include errors, can be used unchanged.
* Bad, because every error text has to be copied from PostgreSQL and kept in step with its version.
* Bad, because the parser library alone is not enough. The patch or C code is extra work, and neither had been tried.

### Confirmation

Milestone 6 ends only when all of Tier A, the group of PostgreSQL's tests that Phase 1 must pass, passes against PostgreSQL's unchanged
expected output, which contains the error texts. Only row order may differ where a query does not ask for one, and any other accepted
difference is listed and approved by the owner.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`. The part about what `libpg_query`
drops was added in commit `4198176`, after the prototype ([ADR-0002](0002-parser-linking.md)).

Related: [ADR-0015](0015-postgresql-parser.md) on the parser, [ADR-0047](0047-postgresql-as-oracle.md) on a real PostgreSQL server as the
judge.

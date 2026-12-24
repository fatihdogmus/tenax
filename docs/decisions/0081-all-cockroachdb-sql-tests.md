---
status: rejected
date: 2026-12-24
decision-makers: owner
---

# ADR-0081: Take over all of CockroachDB's SQL tests

## Context and problem

CockroachDB is a distributed SQL database that also speaks PostgreSQL's protocol. Its version `v23.2.15` may be used, because it is under
the Apache License 2.0 ([ADR-0005](0005-code-from-cockroachdb.md)). It has a large set of SQL tests. Should Tenax take over all of them?

## Considered options

* **Take over all of the SQL tests,** converted to PostgreSQL's SQL
* **Take eight files**

## Decision

We turned this down, because a sample suggests that only about half of the tests would agree with PostgreSQL after a conversion, and most of
those repeat PostgreSQL's own *regression suite*, its set of tests, which Tenax already runs.

The tests that are not taken hold 31,420 statements. The figure of one half comes from reading a sample, not from running all of them.

We chose eight files instead, to be taken in Milestone 5. They use odd values as *index keys*, the values by which an index finds rows.
CockroachDB also turns values into sorted bytes, as Tenax does, so it breaks in the same places. The files are named in
[ADR-0005](0005-code-from-cockroachdb.md).

The rules for borrowed tests are in [testing.md](../testing.md#borrowed-scenarios).

### Consequences

* Good, because nobody has to convert a large set of tests of which only about half would agree with PostgreSQL.
* Bad, because the tests that would agree and do not repeat PostgreSQL's suite are left out too.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f4b4a8b`.

Related: [ADR-0080](0080-borrowed-tests.md) on borrowing tests.

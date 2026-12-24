---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0047: Let a real PostgreSQL server decide unclear behaviour

## Context and problem

Applications connect to Tenax as if to PostgreSQL. It is often unclear what PostgreSQL does exactly, for example with a type, a *coercion*
(an automatic change of a value's type) or an error. PostgreSQL's test suite does not cover every case. Who decides what Tenax must do?

## Considered options

* **A real PostgreSQL server:** run the statement on it and do the same

No other options were written down.

## Decision

We chose **a real PostgreSQL server as the *oracle***, the program whose answer counts as correct, because applications expect Tenax to
behave like PostgreSQL.

* The server has a pinned version, which means one exact release ([ADR-0065](0065-postgresql-18-6.md)).
* When behaviour is unclear, we run the statement on it. Tenax must give the same output, error message, detail, hint and *SQLSTATE* (the
  five-character error code), exactly.
* The same server judges newly generated random queries: each runs on Tenax and on PostgreSQL, and the answers are compared.

The details are in [testing.md](../testing.md#the-nine-layers) and in
[postgres-compatibility.md](../postgres-compatibility.md#errors).

### Consequences

* Good, because a question about behaviour is settled by running it, also for cases that no test file has.
* Good, because random queries can be checked without anyone writing the expected answer by hand.
* Bad, because Tenax has to match PostgreSQL's choices exactly, down to the text of an error.
* Bad, because a running PostgreSQL server is needed to get or to compare answers.
* Bad, because PostgreSQL waits for locks and Tenax does not. Its output therefore cannot judge sessions that overlap
  ([ADR-0083](0083-serial-order.md)).

### Confirmation

Milestone 3 ends only when generated expressions, compared with PostgreSQL, pass for a fixed number of random runs in CI, the checks that
run on every push.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0046](0046-postgresql-test-suite.md) on PostgreSQL's test suite and [ADR-0040](0040-exact-errors.md) on errors.

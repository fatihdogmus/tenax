---
status: superseded by ADR-0076
date: 2026-12-24
decision-makers: owner
---

# ADR-0028: Always refuse `SKIP LOCKED`

## Context and problem

`SELECT ... FOR UPDATE SKIP LOCKED` means: give me these rows, but leave out those that another transaction has locked. Job queues
use it, so that each worker takes a different job. Tenax does not lock rows in the way PostgreSQL does: a locking clause only makes
the transactions conflict at commit ([ADR-0027](0027-row-locks-conflict.md)). So there is nothing to skip. What should the clause
do?

## Considered options

* **Refuse it with an error**
* **Ignore it silently** and run the statement as a plain `FOR UPDATE`

## Decision

We chose **an error, `0A000` (`feature_not_supported`)**, because silently ignoring the clause would break job queues. `NOWAIT` got
the same answer.

The details are in [transactions.md](../transactions.md#row-locks).

### Consequences

* Good, because no program can believe that it skips locked rows while it does not.
* Bad, because every program that sends the clause gets an error.
* Bad, because `pgmq`, an extension planned for after v1.0, relies on the clause.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

It was replaced because Keycloak, which Tenax must run unmodified, sends `SKIP LOCKED` in normal work. The error stays the default,
and a setting now allows the clause: [ADR-0076](0076-skip-locked-opt-in.md).

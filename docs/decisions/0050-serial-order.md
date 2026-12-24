---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0060
---

# ADR-0050: Judge overlapping transactions by serial order, not by PostgreSQL's text

## Context and problem

Some borrowed tests use several sessions whose transactions overlap, and try to break a rule together, such as a foreign key
([borrowed tests](../choices.md#borrowed-tests)). PostgreSQL's isolation tests of this kind print which transactions had to wait for a
lock. Tenax never waits: of two transactions that conflict, one gets an error instead
([ADR-0016](0016-row-locks-conflict.md)). A correct Tenax therefore cannot print the same text. How do we judge such a test?

## Considered options

* **Compare the output with PostgreSQL's text**
* **Compare what was read and left with a serial order on PostgreSQL**

## Decision

We chose **serial order**, because PostgreSQL waits for locks and Tenax does not. A *serial order* runs the transactions one
after the other, with no overlap.

The committed transactions must have read and left the same rows as in some serial order of them on PostgreSQL 18. At least
one transaction must commit. The rule is in [testing.md](../testing.md#borrowed-scenarios).

### Consequences

* Good, because a correct Tenax can pass although it never waits.
* Good, because PostgreSQL still decides which results are right.
* Good, because a run in which every transaction fails does not pass.
* Bad, because it does not notice a stale read (a read of old data) that some serial order explains.
* Bad, because it does not notice a needless conflict, as long as one transaction commits.

For runs inside the simulation, where a simulated store takes the place of FoundationDB, there is a stricter check
([ADR-0051](0051-replay-commits.md)).

### Confirmation

Milestone 5 ends only when, in the three borrowed isolation tests, the committed transactions give the same reads and final
tables as some serial order of them on PostgreSQL 18, and at least one transaction commits.

## Pros and cons of the options

### Compare the output with PostgreSQL's text

* Bad, because the text says who had to wait, which a correct Tenax cannot reproduce.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `9839d16`.

Related: [ADR-0015](0015-always-strictly-serializable.md) on the isolation that Tenax gives, and
[ADR-0034](0034-postgresql-as-oracle.md) on PostgreSQL as the judge.

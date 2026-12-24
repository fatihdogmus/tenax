---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0033: Hand out sequence numbers from blocks that an epoch can cancel

## Context and problem

A *sequence* hands out numbers with `nextval()`, for example for new row ids. If every call changed one counter in FoundationDB,
inserts that run at the same time would conflict on it. `setval()`, `ALTER SEQUENCE` and `DROP SEQUENCE` must still take effect on
every SQL node. How does Tenax hand out numbers?

## Considered options

* **Each SQL node reserves a block of numbers, which an epoch can cancel**
* **One counter key that every `nextval()` changes**

## Decision

We chose **blocks with an epoch**, because concurrent inserts then never contend on a single counter key.

* A node reserves a block, for example 1,000 numbers, in a short transaction of its own, and hands them out from memory.
* The sequence has an *epoch*, a counter that `setval`, `ALTER SEQUENCE` and `DROP SEQUENCE` raise. The first `nextval()` of each
  transaction reads it, without risk of conflict. If it has risen, the node throws its block away.
* `setval()` commits at once, so it survives a rollback, as in PostgreSQL. It aborts no other transaction.
* A sequence that the open transaction created or altered is served inside that transaction, without a block. A separate
  transaction could not see it, so `BEGIN; CREATE TABLE t (id serial, ...); INSERT INTO t ...` would fail. This rule was added in
  commit `f4b4a8b`.

The details are in [transactions.md](../transactions.md#sequences).

### Consequences

* Good, because most `nextval()` calls change nothing in FoundationDB.
* Bad, because there are gaps in the numbers.
* Bad, because numbers from different nodes are not in order of time.
* Bad, because the first `nextval()` of each transaction costs one small read, which can run at the same time as other reads.
* Bad, because only transactions that start after a `setval` or `RESTART` has committed are sure to see it.

### Confirmation

Milestone 5 ends only when simulated clusters and `pkg/verify`, Blood's model checker, pass for concurrent `nextval`, `setval` and
`ALTER SEQUENCE`, and when a table with a `SERIAL` column can be created and filled in one transaction.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

`ALTER SEQUENCE` and `DROP SEQUENCE` are schema changes, so they also follow
[ADR-0035](0035-schema-changes-abort-only-users.md). Related: [ADR-0075](0075-retry-only-whole-transactions.md), as a retry may
also leave gaps.

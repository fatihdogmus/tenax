---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0061
---

# ADR-0040: Add long transactions and lock waiting after v1.0

## Context and problem

Tenax stores its data in FoundationDB, and one FoundationDB transaction may last about 5 seconds and write at most 10 MB. It also never
makes one transaction wait for a lock of another: a conflict is found at `COMMIT`, and one side fails with `40001`, the error that asks
the application to try again. PostgreSQL allows long transactions and waits for locks. Should v1.0 do the same?

## Decision drivers

* Doing so needs Tenax's own layer of locks and versions on top of FoundationDB. This is the riskiest part of the whole design.
* It should be possible to add it later without rewriting the parser, the planner or the executor, the part that runs a query.

## Considered options

* **Add them after v1.0**
* **Include them in v1.0**

## Decision

We chose **after v1.0**, because they need an own layer of locks and versions, the riskiest part of the whole design.

Two things are done now, so that the layer fits in later:

* The executor reads and writes only through the methods of `tenax-txn`, the package that handles transactions.
* Each stored row starts with a version byte, so that a new format can live next to the old one.

Milestone 7 measures how long the transactions of real applications last. The owner then decides whether this work moves earlier.

The planned design is in [future/long-transactions.md](../future/long-transactions.md).

### Consequences

* Good, because v1.0 does not have to handle the distributed failures that such a layer brings. FoundationDB alone guards against them.
* Bad, because a transaction over about 5 seconds or 10 MB fails in v1.0. Bulk loads need their own, opt-in way
  ([ADR-0019](0019-copy-all-or-nothing.md)).
* Bad, because an application that expects PostgreSQL to wait for locks has to retry on `40001` when many transactions change the same row.
* Bad, because some real applications are affected: Keycloak's normal first start takes too long for one transaction
  ([Keycloak's first start](../choices.md#the-first-start-of-keycloak)).

### Confirmation

Milestone 7 ends only when the owner has the report on transaction lifetimes.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`. The result of Milestone 7's measurement can
make us look at it again.

Related: [ADR-0014](0014-one-foundationdb-transaction.md) on one FoundationDB transaction for each SQL transaction, and
[ADR-0016](0016-row-locks-conflict.md) on row locks.

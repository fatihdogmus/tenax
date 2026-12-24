---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0061
---

# ADR-0014: Run each SQL transaction as exactly one FoundationDB transaction

## Context and problem

FoundationDB, the store under Tenax, has transactions of its own, and they are limited. One lasts about 5 seconds and writes at most
10 MB, a number that also counts the keys it declares for conflict checks. Is a SQL transaction one FoundationDB transaction, or do
we build our own transactions on top?

## Considered options

* **One FoundationDB transaction** for each SQL transaction
* **Our own layer of locks and row versions** in FoundationDB, for longer and larger transactions
  ([ADR-0040](0040-long-transactions-later.md))

## Decision

We chose **one FoundationDB transaction for each SQL transaction**, through v1.0. The own layer is put off until after v1.0, because
it is the riskiest part.

Some work is split over several FoundationDB transactions on purpose: a `COPY` that the user asked to have split
([ADR-0019](0019-copy-all-or-nothing.md)), the online schema changes planned for Phase 2
([ADR-0025](0025-online-schema-changes.md)) and the batched `UPDATE` and `DELETE` planned for Milestone 9. Tenax also uses small
transactions of its own, for example to reserve sequence numbers ([ADR-0022](0022-sequence-blocks.md)).

The details are in [transactions.md](../transactions.md#limits-and-copy) and [foundationdb.md](../foundationdb.md#limits).

### Consequences

* Good, because short transactions pay no extra cost for a layer of our own.
* Good, because FoundationDB alone protects v1.0 from failures that a protocol of our own would bring back, such as locks left by a
  dead node.
* Bad, because a transaction that runs longer than about 5 seconds, or writes more than 10 MB, fails.
* Bad, because some real programs hit this. Keycloak's normal first start keeps a transaction open for about 11 seconds, so its
  tables must be installed another way ([Keycloak's first start](../choices.md#the-first-start-of-keycloak)).

### Confirmation

Milestone 7 measures how long the transactions of Gitea and Keycloak live. It ends only when the owner has that report.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

The interfaces of `tenax-txn` and `tenax-storage` are kept free of raw FoundationDB handles, so the own layer can be added later
without changes to the planner or the executor. The owner decides after Milestone 7 whether it moves earlier. The plan is in
[long-transactions.md](../future/long-transactions.md).

Related: [ADR-0015](0015-always-strictly-serializable.md) on isolation, [ADR-0020](0020-write-buffer.md) on the write buffer.

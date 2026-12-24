---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0025: Change large tables online, in four states

## Context and problem

Some *schema changes* have to read every row of a table: building an index, or checking a new constraint against the old rows. One
FoundationDB transaction lasts about 5 seconds and can write 10 MB. So one transaction can do this only for a small table, and
that is all that Phase 1 offers. A large table needs many transactions, while users keep writing to it. How is such a change made
safely?

## Decision drivers

* It must work on tables far larger than 10 MB.
* Reads and writes of users must go on during the change.
* An index must never differ from the rows of its table.

## Considered options

* **Four states**, based on the design that Google describes for its database F1, and on FoundationDB's Record Layer
* **The same without the state `DELETE_ONLY` and without the waiting time**

## Decision

We chose **four states, in Phase 2**: `ABSENT`, `DELETE_ONLY`, `WRITE_ONLY` and `PUBLIC`. A change moves through them one step at a time,
because it cannot fit into one transaction. The reason for taking these designs as the model was not written down at the time.

* Every step to a new state writes the table's schema key ([ADR-0024](0024-schema-changes-abort-only-users.md)). A write transaction that
  works with an earlier state cannot commit after it.
* As a second line of defence, Tenax waits longer than a FoundationDB transaction can live before it takes the next step.
* In `WRITE_ONLY`, new writes keep a new index up to date while background workers fill it from the old rows.

The state `DELETE_ONLY` and the waiting time may be unnecessary, because the schema keys already stop old transactions. They may
only be removed if `pkg/verify` proves it. `pkg/verify` is Blood's model checker, which tries every possible order of steps. The
removal then gets a new record.

The details are in [catalog.md](../catalog.md#online-schema-changes).

### Consequences

* Good, because large tables can get indexes and constraints without blocking the work of users.
* Bad, because until Phase 2 such changes work only on tables that fit into one transaction.
* Bad, because it needs saved job state, background workers that can continue after a crash, and a way to undo a failed change.
* Bad, because every step aborts running write transactions that used the table.
* Bad, because one state and the waiting time may be work and waiting for nothing.

### Confirmation

These are exit criteria of Milestone 8:

* `pkg/verify` proves that no order of state changes breaks a safety rule.
* Simulations with faults show no difference between indexes and rows.
* A unique index is built on a table of more than 1 GB on a real cluster, under continuous writes and without downtime.

## More information

The paper: [Online, Asynchronous Schema Change in F1](https://research.google/pubs/online-asynchronous-schema-change-in-f1/).

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

A proof that `DELETE_ONLY` or the waiting time is not needed would make us look at this record again.

Related: [ADR-0023](0023-catalog-in-foundationdb.md) on the catalog.

---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0062
---

# ADR-0020: Keep a transaction's writes in memory until `COMMIT`

## Context and problem

A transaction must see its own earlier writes, a failed statement must leave nothing behind, and `ROLLBACK TO SAVEPOINT` must undo
the writes made since a *savepoint*, a mark inside the transaction. A statement such as `INSERT INTO t SELECT * FROM t` must also
end, although it adds rows to the table it reads. Where do a transaction's writes wait until `COMMIT`?

## Considered options

* **A buffer in the memory of the SQL node,** sent to FoundationDB at `COMMIT`
* **Write them into FoundationDB as pending entries before `COMMIT`,** which is planned only after v1.0, for long and large
  transactions ([ADR-0040](0040-long-transactions-later.md))

## Decision

We chose **a buffer in memory**. It remembers for each write which statement and which savepoint made it.

* A statement reads what FoundationDB holds together with the writes of **earlier** statements, never its own. So
  `INSERT INTO t SELECT * FROM t` ends, and a failed statement leaves no part of its writes.
* Each savepoint is a layer of the buffer, and rolling back removes layers.
* `ROLLBACK TO SAVEPOINT` drops writes, but never the record of what was read. The client has already seen those values and may act
  on them, so forgetting the reads would allow wrong results. This rule was added in commit `f4b4a8b`.

The details are in [transactions.md](../transactions.md#writes-and-savepoints).

### Consequences

* Good, because statements and savepoints can be undone without any call to FoundationDB.
* Bad, because all writes of a transaction are held in the SQL node's memory until `COMMIT`.
* Bad, because every read has to merge the data from FoundationDB with the buffer.
* Bad, because a transaction can still fail with `40001`, a conflict, over rows that it read after a savepoint and then rolled back.

### Confirmation

Milestone 2 ends only when a generated test of transactions and savepoints matches a simple reference database. The test must fail
when rolling back also forgets what was read.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0014](0014-one-foundationdb-transaction.md) on the transaction model, [ADR-0022](0022-sequence-blocks.md) on
sequences that are served from the buffer.

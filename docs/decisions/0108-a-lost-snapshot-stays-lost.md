---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0096 (what a transaction may still do after its renewal failed)
---

# ADR-0108: A transaction that lost its snapshot can never commit, whatever it rolls back

## Context and problem

A transaction that lives longer than a few seconds [renews its snapshot](0096-renew-the-snapshot.md). If somebody changed what it has read, or if
FoundationDB recovers from a failure, the statement that runs or comes next fails with `40001`. PostgreSQL lets a client go on after an error: it
goes back to a savepoint (`ROLLBACK TO SAVEPOINT`), or catches the error in an `EXCEPTION` block of a function. Some drivers do this by
themselves. But Tenax [never forgets what a transaction has read](0031-write-buffer.md), so going back does not make the old data valid again.
What may such a transaction still do?

## Decision drivers

* No transaction commits on data that has changed.
* The client sees what it would see on PostgreSQL.

## Considered options

* **As PostgreSQL does:** going back works, but everything that touches data fails again, and so does `COMMIT`
* **Refuse to go back:** `ROLLBACK TO SAVEPOINT` itself fails, and `EXCEPTION` blocks cannot catch the error
* **Start again from the savepoint** on a new snapshot

## Decision

We chose **what PostgreSQL does**. Its strictest level, `SERIALIZABLE`, knows the same situation: a transaction that is already certain to fail. We tried it on
PostgreSQL 18.6:

| After the first `40001` | PostgreSQL 18.6 |
|---|---|
| `ROLLBACK TO SAVEPOINT` | Succeeds |
| The same query again | `40001` |
| `SELECT 1`, which reads no table | Succeeds |
| A function that catches the error with `EXCEPTION WHEN OTHERS` | Succeeds |
| `COMMIT` at the end, also after that function | `40001`, and nothing was written |

`tenax-txn` therefore marks the transaction as *lost*. The mark goes away only when the whole transaction ends. While it is set, every request to read, write or
lock data fails with `40001`, and so does `COMMIT`. A transaction that only read is not lost before it asks for data that its old snapshot can no longer give. The rules are in [transactions.md](../transactions.md#a-lost-snapshot).

### Consequences

* Good, because one mark in one place decides, and no savepoint or function can get around it.
* Good, because clients and drivers meet nothing new.
* Bad, because a function that catches the error and tries again in a loop never gets further. PostgreSQL has the same trap. `statement_timeout` ends it.
* Bad, because the client may do useless work between the first error and `COMMIT`.

### Confirmation

* Milestone 3: a scenario repeats the table above on PostgreSQL 18 and on Tenax, with a renewal that failed. It fails when the mark is part of what a savepoint restores.
* Milestone 12: the same for `EXCEPTION` blocks, in simulation.

## Pros and cons of the options

### Refuse to go back

* Good, because the client learns at once that nothing can be saved.
* Bad, because PostgreSQL does not answer `ROLLBACK TO SAVEPOINT` this way, and drivers may hide the real error behind the unexpected one.

### Start again from the savepoint

* Good, because some transactions could be saved.
* Bad, because the client has already seen what was read before, and may have acted on it. The result could be wrong without any error.

## More information

* The question came up while reading how CockroachDB (newer than `v23.2.15`, read for ideas only) treats `EXCEPTION` blocks: it
  [refuses to create a function](https://github.com/cockroachdb/cockroach/blob/11147ab57483aac4cbd8bf18193ff0492f409db6/pkg/sql/opt/optbuilder/plpgsql.go)
  that catches `40001` by name.
* The experiment: two serializable sessions both read a table and each changes one row. The second one commits, and then the first one goes on.
* Until this record, the plan for Milestone 12 spoke of "savepoint recovery under `40001`", which is not possible.

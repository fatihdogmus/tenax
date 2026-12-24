---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0074: A transaction's view of the data begins at its first statement

## Context and problem

A transaction in Tenax reads the data as it was at one moment. FoundationDB marks that moment with a *read version*, a number that
Tenax asks for. FoundationDB also gives a transaction only about 5 seconds. Does Tenax ask for the read version at `BEGIN`, or
later?

## Considered options

* **At the first statement**
* **At `BEGIN`**

## Decision

We chose **the first statement**, because PostgreSQL does the same, and because the time that a client waits after `BEGIN` then
does not count towards the 5 seconds.

`BEGIN`, `SET` and `SHOW` do not fetch the read version.

The details are in [transactions.md](../transactions.md#isolation-and-the-view-of-the-data).

### Consequences

* Good, because a transaction sees what was committed before its first statement, as in PostgreSQL.
* Good, because a client may pause after `BEGIN` without losing time.
* Bad, because the storage layer fetches the read version when it begins a transaction, so SQL's `BEGIN` must not start one yet.
* Bad, because this helps only before the first statement. Pauses later in the transaction still count, and PostgreSQL clients
  often stay idle inside open transactions.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f4b4a8b`. It came out of a study of
CockroachDB's tests.

Related: [ADR-0025](0025-one-foundationdb-transaction.md) on the 5-second limit, [ADR-0026](0026-always-strictly-serializable.md)
on isolation.

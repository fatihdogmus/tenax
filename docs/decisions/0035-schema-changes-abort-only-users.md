---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0091
---

# ADR-0035: A schema change aborts only the transactions that used the changed object

## Context and problem

A *schema change*, such as `ALTER TABLE` or `DROP TABLE`, can commit while other transactions use the old table. FoundationDB
finds conflicts at commit. A transaction declares a *read conflict range*, a set of keys it depends on. Its commit fails if another
transaction has written one of them since it started to read. Tenax reports this as the SQL error `40001` (serialization failure),
and the client can try again. Which running transactions should a schema change abort?

## Decision drivers

* No transaction may write rows that follow an outdated schema.
* A schema change should not abort transactions that have nothing to do with it.

## Considered options

* **One key for each object and each name**, written by schema changes
* **One conflict on the global version key** of the catalog ([ADR-0034](0034-catalog-in-foundationdb.md))

## Decision

We chose **one key for each object and each name**. A conflict range on the single global key would abort every running write transaction on
every schema change anywhere in the cluster. PostgreSQL's parallel test schedule, which runs many test files at once, would trigger this all
the time.

* A transaction declares read conflict ranges on the keys of every object it used and every name it looked up. It does not need to
  read them.
* Names that were looked up and not found count too.
* What a statement depends on counts as used. A statement on a table also depends on its indexes and constraints, and on the views,
  types and functions it went through.
* A schema change writes the keys of everything it creates, changes or drops.

The details are in [catalog.md](../catalog.md#which-transactions-a-schema-change-aborts), and the keys are in
[storage.md](../storage.md#key-layout).

### Consequences

* Good, because when a schema change commits first, exactly the write transactions that depended on the changed objects or names abort with
  `40001`.
* Good, because none of them can write rows that follow the old schema.
* Good, because it costs no extra reads.
* Bad, because the engine must record every use, also the indirect ones. A use that is missed would let a transaction commit against an
  outdated schema.
* Bad, because these conflict ranges count towards FoundationDB's limit of 10 MB per transaction.
* Bad, because a write transaction that used a changed object still fails, and must be run again.

### Confirmation

Milestone 2 ends only when a simulation of several SQL nodes shows that a schema change aborts every write transaction that used
the object or name, and no transaction that did not.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0036](0036-online-schema-changes.md) uses the same keys for schema changes of large tables.

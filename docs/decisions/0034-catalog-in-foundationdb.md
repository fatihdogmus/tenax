---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0089, ADR-0090
---

# ADR-0034: Keep the catalog in FoundationDB, cached on every node

## Context and problem

The *catalog* is the database's description of itself: its tables, columns and types. A statement needs it to know what its names
mean. Tenax runs many SQL nodes, and they hold no durable state. A *schema change*, such as `CREATE TABLE`, can come through any
of them. Where does the catalog live, and how does a node know that its copy is current?

## Decision drivers

* SQL nodes hold no durable state.
* Checking that a cached copy is current should cost no extra read.
* A schema change that is not committed yet must be visible only to its own transaction.

## Considered options

* **Keep the catalog in FoundationDB and cache it on every node**

No other options were written down.

## Decision

We chose **to keep all catalog tables in FoundationDB and to cache them on every node**, because SQL nodes hold no durable state
([ADR-0009](0009-all-data-in-foundationdb.md)), and because checking the cached copy then costs no extra read.

* There is one version number for the whole cluster, in the key `\xff/metadataVersion`. A committed schema change raises it, except one of a
  temporary table or another temporary object. The number tells a node whether its cached copy is current.
* FoundationDB returns this number together with the *read version*, the point in time at which a transaction reads the data.
* Uncommitted schema changes live in a layer of their own on top of the cached catalog. Only their transaction sees it, and it disappears on
  rollback.
* Cached prepared statements and query plans are worked out again when the number or the transaction's own layer changes.
* Phase 1 reloads the whole catalog when the number changes. Phase 2 reloads only what changed.

Which running transactions a schema change aborts is a separate decision ([ADR-0035](0035-schema-changes-abort-only-users.md)). The details
are in [catalog.md](../catalog.md#the-catalog-and-its-cache).

### Consequences

* Good, because the check for a current catalog costs no extra read.
* Good, because a schema change and its catalog rows are committed in one FoundationDB transaction.
* Bad, because in Phase 1 one schema change of a permanent object, anywhere in the cluster, makes every node load the whole catalog again.
* Bad, because names must be looked up in two layers, the cached catalog and the transaction's own changes.

### Confirmation

These are exit criteria of the plan:

* Milestone 2: a test against a simple reference database includes schema changes that `ROLLBACK TO SAVEPOINT` undoes.
* Milestone 5: a prepared statement is planned again after `ALTER TABLE` and after `ROLLBACK TO SAVEPOINT`.
* Milestone 9: reloading only what changed passes the simulation of several nodes, with less than 1 ms of overhead on 10,000 tables.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0016](0016-postgresql-catalog-data.md) on where the built-in catalog data comes from, and
[ADR-0036](0036-online-schema-changes.md) on schema changes of large tables.

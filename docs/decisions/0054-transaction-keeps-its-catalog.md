---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0023 (which cached catalog a transaction uses)
amended-by: ADR-0061
---

# ADR-0054: A transaction uses the catalog of its own view of the data until it ends

## Context and problem

Each server keeps a copy of the catalog (the list of tables, columns, indexes and so on) in memory.
[ADR-0023](0023-catalog-in-foundationdb.md) replaces the copy when a schema change has happened. One server runs many transactions at once,
and some of them began before the change. Such a transaction still reads old data. If it uses the new catalog, it may read through an index
that did not exist when its view of the data was taken. That index is empty there, so rows are missing from the result and nobody notices.
Which catalog does a transaction use?

## Decision drivers

* Data and catalog must always come from the same version of the database.
* A transaction that only reads is never checked at commit, so conflict ranges do not protect it.
* Schema changes should not make reading transactions fail.

## Considered options

* **Each transaction keeps the catalog that belongs to its view of the data**
* **All transactions use the newest catalog of the server**
* **End all older transactions of the server when the catalog changes**

## Decision

We chose that **each transaction keeps its catalog**, because it is the only option in which data and catalog always fit together and
nobody is interrupted.

The cache keeps every object as an unchangeable version. A catalog is a set of such versions, and a transaction holds on to the one that
belongs to its view of the data. A newer one can be loaded beside it. This is built with the catalog in Milestone 2. The details are in
[catalog.md](../catalog.md#the-catalog-and-its-cache).

### Consequences

* Good, because a schema change can never give a running query wrong results.
* Good, because reading transactions run on undisturbed during a schema change.
* Bad, because several catalogs can be in memory at once. Objects that did not change are shared between them.
* Bad, because a cached plan must be looked up by the versions of the objects it uses, not by one number.

### Confirmation

A simulation runs reading transactions beside `CREATE INDEX` and `DROP INDEX` on the same server and compares their results with a full scan of
the same version. The test fails when all transactions use the newest catalog.

## More information

* Google's F1 also reads with the schema that belongs to the version it reads:
  [Online, Asynchronous Schema Change in F1](https://www.vldb.org/pvldb/vol6/p1045-rae.pdf), section 4.5, footnote 4.
* Azure SQL keeps several versions of each object for the same reason:
  [MD-MVCC, VLDB 2025](https://www.vldb.org/pvldb/vol18/p4791-antonopoulos.pdf), section 3.
* The gap was found by reading the design, not by a failing test. No engine existed yet.

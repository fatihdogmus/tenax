---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0024: Build B-tree indexes first and GIN indexes in Phase 3

## Context and problem

PostgreSQL has several *index families*, kinds of index that serve different queries. A *B-tree* index keeps values in sorted order. A *GIN*
index finds single elements inside a value, such as words in a text. Which families does Tenax build, and when?

## Considered options

* **B-tree indexes in Phase 1 and GIN indexes in Phase 3**

No other options were written down.

## Decision

We chose **B-tree indexes in Phase 1 and GIN indexes in Phase 3**. A B-tree index maps directly onto FoundationDB's sorted keys. GIN
indexes are for `JSONB`, arrays and full-text search, which belong to the part of PostgreSQL that Phase 3 adds.

* Phase 1 includes unique, multi-column, partial and expression indexes, and indexes that carry extra columns (`INCLUDE`).
* A GIN index is updated in the same transaction as the row, and is planned to be built for existing rows through online schema changes
  ([ADR-0036](0036-online-schema-changes.md)).
* The families GiST, SP-GiST and BRIN come after v1.0. The reason was not written down at the time.

The details are in [storage.md](../storage.md#index-families).

### Consequences

* Good, because B-tree indexes need no structure of their own on top of FoundationDB.
* Bad, because queries that need GIN indexes wait until Phase 3.
* Bad, because v1.0 has no GiST, SP-GiST or BRIN indexes. Built-in extensions that need GiST wait too.
* Bad, because a GIN index writes an entry for each element it finds, and these writes count against the size limit of a transaction.

### Confirmation

Milestone 5 ends only when a checker that compares indexes with their tables finds an index entry that was damaged on purpose, and
finds nothing after the tests. Milestone 11 ends only when PostgreSQL's tests for GIN indexes pass, apart from row order where a query
does not ask for one, and simulated runs of building a GIN index during updates and network partitions pass.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0022](0022-key-encoding.md) on key encoding, [ADR-0059](0059-built-in-extensions.md) on built-in extensions.

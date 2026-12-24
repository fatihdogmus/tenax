---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0094
---

# ADR-0020: Store rows in primary key order, or under a random number if there is no key

## Context and problem

FoundationDB stores pairs of a key and a value, sorted by key. It spreads ranges of keys over several machines. Tenax must choose the
key under which each row is stored. A table with a *primary key* has a column or columns that identify each row. A table without one
has nothing of its own to store a row under. Under which key is a row stored?

## Decision drivers

* Reading one row by its primary key should be one read.
* Rows that belong together should stay next to each other.
* Inserting rows should not make one machine do all the work.

## Considered options

* **The primary key, in sorted order**, for tables that have one
* **A random 128-bit number**, for tables without a primary key
* **A counter**, for tables without a primary key

## Decision

We chose **the primary key in sorted order**, because a row is then found with one read, rows with a shared key start stay next to
each other, and a range of keys or an `ORDER BY` on the key can be read in order.

For a table without a primary key we chose **a random 128-bit number** as a hidden row ID. It avoids a *hot spot*, a place that gets
far more writes than the rest, and no SQL node has to coordinate with another. The random numbers come from a source that tests can
replace, so a simulated run stays repeatable.

The details are in [storage.md](../storage.md#key-layout).

### Consequences

* Good, because rows of a table without a key are spread out, not all written to the same place.
* Bad, because primary keys that grow steadily, such as serial numbers, still make a hot spot until hash buckets arrive
  ([ADR-0021](0021-hash-buckets.md)).
* Bad, because rows of a table without a key are stored in random order, not in the order they were inserted.
* Bad, because the primary key is part of the FoundationDB key, which has a size limit of 10 kB.

### Confirmation

Milestone 4 ends only when schemas that name no shard key, a column that says how to split a table, spread over at least three FoundationDB
storage servers.

## Pros and cons of the options

### A counter

* Bad, because every insert would go to the same end of the table and make a hot spot.
* Bad, because the SQL nodes would have to coordinate to hand out numbers.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0021](0021-hash-buckets.md) on hot keys, [ADR-0022](0022-key-encoding.md) on how keys are turned into bytes.

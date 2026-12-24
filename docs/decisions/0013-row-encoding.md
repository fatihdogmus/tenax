---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0058, ADR-0067
---

# ADR-0013: Store rows by column number, so that adding a column rewrites nothing

## Context and problem

Each row is stored as a FoundationDB value. Users add and drop columns in tables that already hold many rows. FoundationDB accepts
values of at most 100 kB, and rows can be larger. How is a row turned into bytes?

## Decision drivers

* `ADD COLUMN` and `DROP COLUMN` should not rewrite the table.
* Rows larger than one FoundationDB value must work.
* A later design must be possible without rewriting rows that are already stored.

## Considered options

* **A versioned row format that finds each value by its column number**

No other options were written down.

## Decision

We chose **a row format that finds each value by its column number** (`attnum`, the number PostgreSQL gives each column of a table), because
`ADD COLUMN` and `DROP COLUMN` then need no rewrite of the table.

* A row over 100 kB is split over several entries next to each other, without the user noticing.
* Every row starts with a byte that gives its format version. It is there so that the planned design for long transactions
  ([long-transactions.md](../future/long-transactions.md)) can be added without rewriting old rows.
* Like the key encoding, the hot code of the row format may not allocate memory ([ADR-0012](0012-key-encoding.md)).

The details are in [storage.md](../storage.md#key-and-row-encoding).

### Consequences

* Good, because adding or dropping a column does not touch the stored rows.
* Good, because a later row layout can live next to old rows.
* Bad, because dropping a column does not remove its values from rows that are already stored.
* Bad, because a large row takes several entries, which have to be read and written together.

### Confirmation

Milestone 2 ends only when property tests, which check a rule against generated input, pass: rows survive encoding and decoding, also
rows over 100 kB that are split, and the `@budget` limits on memory use hold.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0012](0012-key-encoding.md) on keys, [ADR-0040](0040-long-transactions-later.md) on long transactions,
[ADR-0048](0048-stored-format-versions.md) on format versions.

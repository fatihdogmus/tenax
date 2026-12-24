---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0022: Encode keys so that their bytes sort like the SQL values

## Context and problem

FoundationDB keeps keys sorted by their bytes. A SQL value such as a number or a piece of text has to be turned into bytes before it
can be part of a key. SQL has its own order for values, with `ASC` or `DESC` and with `NULL` (no value) first or last. How are SQL
values turned into keys?

## Considered options

* **An order-preserving encoding:** the bytes of `a` sort before the bytes of `b` exactly when `a` is smaller than `b` in SQL

No other options were written down.

## Decision

We chose **an order-preserving encoding of our own**, because primary keys and indexes are stored in sorted order, so that a range of
values or an `ORDER BY` can be read straight from FoundationDB.

* It covers `ASC` and `DESC`, `NULLS FIRST` and `NULLS LAST`, and `numeric`, PostgreSQL's number type with any precision.
* Hot encoding and decoding code, the code that runs very often, may not allocate memory or copy buffers. The compiler checks this with
  `@budget`, an annotation that limits what a function may do, so that nobody adds a hidden allocation by accident.

The details are in [storage.md](../storage.md#key-and-row-encoding).

### Consequences

* Good, because FoundationDB's own order is the SQL order, so no sorting is needed to read by key.
* Good, because a hidden allocation in the hot code is a compile error.
* Bad, because every type that can be a key needs an encoding that keeps its order.
* Bad, because the memory limit restricts how the hot code can be written.
* Bad, because keys are a stored format: a change to the encoding needs a new format version ([ADR-0078](0078-stored-format-versions.md)).

### Confirmation

Milestone 2 ends only when property tests, which check a rule against generated input, show that the order is kept for all types of Phase 1,
and that the `@budget` limits hold. CI checks `@budget` on every push.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0020](0020-rows-by-primary-key.md) on the key of a row, [ADR-0023](0023-row-encoding.md) on rows,
[ADR-0039](0039-collations.md) on the order of text.

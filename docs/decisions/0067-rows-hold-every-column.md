---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0013 (which columns a stored row holds)
---

# ADR-0067: A stored row holds every column, also those of its key

## Context and problem

A row is stored under its primary key. Keys are written so that their bytes sort like the values, so values that are equal in SQL get the same
bytes. But equal values can look different: `1.0` and `1.00` are equal as `numeric`, and `24:00:00` equals `1 day` as `interval`. The key cannot say
which one the user stored. No document says whether the row repeats the columns of its key. If it does not, `1.00` comes back as something
else, and nothing can repair it. What does a stored row contain?

## Decision drivers

* A value comes back exactly as it was stored.
* The first stored rows must be right, because the lost form cannot be recovered.
* Simple code.

## Considered options

* **Every column, always**
* **Key columns only where the key loses something,** as CockroachDB and MyRocks do
* **No key columns:** rebuild them from the key

## Decision

We chose **every column, always**, because it is the simplest rule, and a mistake in it cannot lose data.

A key gives order and identity. A column's value may be taken from a key only if its type is *faithful*: the key bytes give back exactly the stored value.
One function in `tenax-storage` answers that question. Otherwise the row is read.

"Has this value changed?" follows from the same fact. It compares the stored form and not SQL equality, so changing `1.0` to `1.00` is a change.

The list of types is in [storage.md](../storage.md#key-and-row-encoding).

### Consequences

* Good, because no value is ever invented from a key.
* Good, because reading a row never needs its key.
* Bad, because the primary key is stored twice: 8 bytes more for a `bigint`, 16 for a `uuid`, more for long text.
* Bad, because a query that could be answered from an index alone must read the row for the types that are not faithful. This can be softened
  later: the value of an index entry has a format byte ([ADR-0058](0058-room-in-the-stored-format.md)), so a new format can carry the original.

### Confirmation

* Milestone 2: a property test stores pairs of values that are equal but look different, as primary key columns, and gets each back unchanged.
* Milestone 5: a scan of an index alone gives the same text as a scan of the table, for every type and with such pairs in the data.

## Pros and cons of the options

### Key columns only where the key loses something

* Good, because it saves the space for most tables.
* Bad, because every reader and writer of rows needs the special case, and a type that is forgotten loses data silently.

### No key columns

* Good, because it is the smallest.
* Bad, because it changes what users stored.

## More information

* PostgreSQL's manual lists types whose equal values may look different: `numeric`, `jsonb`, `float` with `-0`
  ([B-tree indexes](https://www.postgresql.org/docs/18/btree.html), 65.1.4.3).
* PostgreSQL had this mistake with `interval` until 16.1: scans of an index alone could give the wrong form
  ([release notes 16.1](https://www.postgresql.org/docs/release/16.1/)).
* PostgreSQL compares the bytes, not the SQL values, when it decides whether a changed parent key must cascade (`ri_triggers.c`, `ri_KeysEqual`).
* CockroachDB (at `v23.2.15`, read for ideas) calls these types composite and keeps the original in the value:
  [encoding tech note](https://github.com/cockroachdb/cockroach/blob/v23.2.15/docs/tech-notes/encoding.md).
* Look again if Milestone 7 shows that the double key costs a noticeable share of space or time.

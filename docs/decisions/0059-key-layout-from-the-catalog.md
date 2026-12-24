---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0010 (where the shape of a key is written down)
---

# ADR-0059: The catalog describes how a table's keys are built

## Context and problem

Rows are stored in the order of their primary key ([ADR-0010](0010-rows-by-primary-key.md)). If the key always grows, as with `serial` or a
time, every new row goes to the end, and one group of storage servers takes all writes. FoundationDB cannot fix that by splitting: the new rows
always land in the last part. The known cure is to put a small hash in front of the key, which [ADR-0011](0011-hash-buckets.md) plans for
Phase 2. If the code assumes everywhere that a row's key is "table number plus primary key", adding the hash later touches storage, planner,
schema changes and backfill. Where does the shape of a key live?

## Decision drivers

* A hash prefix can be added in Phase 2 without touching every package.
* Phase 1 stays as simple as it is.
* The meaning of `serial` does not change: 1, 2, 3, as in PostgreSQL.

## Considered options

* **A description per table and index, stored in the catalog**
* **A fixed shape in the code**, changed in Phase 2
* **Hash prefixes from the start**, for every key that grows

## Decision

We chose **a description per table and index in the catalog**, because it costs one stored value now and keeps the later change in one place.

The description names the parts of the key in order. In Phase 1 there is only one kind: no prefix, then the columns. One function in
`tenax-storage` builds keys and ranges from it, and nothing else in the code knows their shape. This is built with the storage package in
Milestone 2. The rules are in [storage.md](../storage.md#key-layout).

### Consequences

* Good, because Milestone 9 adds a kind of description instead of changing all code that touches keys.
* Good, because one table can change its layout by a rebuild into a new index number, while others stay as they are.
* Bad, because it is a small abstraction for a feature that comes much later.
* Bad, because growing keys stay slow until then. One storage group limits all inserts into such a table. How many that is was not measured.

### Confirmation

* A test or a CI check shows that only `tenax-storage` builds keys of rows and indexes.
* A test adds a second, invented kind of layout, and the property tests for scans and lookups pass with it unchanged.

## Pros and cons of the options

### A fixed shape in the code

* Good, because it is the simplest code today.
* Bad, because the later change is spread over many places, and one forgotten place reads the wrong rows.

### Hash prefixes from the start

* Good, because inserts scale without anybody thinking about it.
* Bad, because every range scan and every `ORDER BY` on the key must merge several scans, also in small databases.

## More information

* FoundationDB says it "has no internal mechanism to resolve hot shards", and that one hot range slows down the whole cluster:
  [design note on hot shards](https://raw.githubusercontent.com/apple/foundationdb/8.0.1/design/hotshard.md).
* Changing it later is expensive elsewhere too: Spanner needs a schema change and backfill for another number of prefixes
  ([schema design](https://docs.cloud.google.com/spanner/docs/schema-design)), and TiDB cannot add `AUTO_RANDOM` to an existing table, except from
  `AUTO_INCREMENT` ([AUTO_RANDOM](https://docs.pingcap.com/tidb/stable/auto-random/)).
* The builders of Aurora DSQL name growing keys and indexes on time as open problems:
  [paper](https://arxiv.org/abs/2607.13276), section 8.3.

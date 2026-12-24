---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0011: Spread hot keys over hash buckets, in Phase 2

## Context and problem

Tenax stores rows and index entries sorted by key ([ADR-0010](0010-rows-by-primary-key.md)). FoundationDB spreads ranges of keys over
several machines. Keys that grow steadily, such as serial numbers or timestamps, all land at the same end, so on the same machine.
Such a *hot spot* limits how many writes the whole cluster can take. How does Tenax spread these writes?

## Considered options

* **Hash buckets:** a small number computed from the key is put in front of the key, so that the keys fall into several separate ranges

No other options were written down.

## Decision

We chose **hash buckets**, because they spread the writes of hot keys over several ranges. They are added in Phase 2, the phase that removes
Phase 1's limits on scaling. In Phase 1, primary keys stay in plain sorted order, which makes range reads and `ORDER BY` on the key easy.

* The bucket is a hash of the key, limited to a fixed number of buckets.
* A read of one key computes the hash and goes to one bucket. A range read reads all buckets at once and merges them in order.
* A primary key or index can ask for buckets. Planned monitoring of hot key ranges can advise it, or move an existing index to buckets
  through an online schema change ([ADR-0025](0025-online-schema-changes.md)).

The details are in [storage.md](../storage.md#key-layout).

### Consequences

* Good, because writes of steadily growing keys can spread over several storage servers.
* Good, because a read of one key still goes to one place.
* Bad, because a range read has to read every bucket and merge the results.
* Bad, because until Phase 2, sequential primary keys and timestamps stay a hot spot.

### Confirmation

Milestone 9 ends only when two things hold. Scans over buckets return the same results as plain table scans, also with range
conditions and `ORDER BY`. And a benchmark of inserts with sequential keys shows linear growth in throughput over storage servers with
buckets, compared with plain sorted keys.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0010](0010-rows-by-primary-key.md) on the key of a row, [correct first, fast later](../choices.md#correct-first-fast-later) on the phases.

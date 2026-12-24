---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0109: Test faults and speed on FoundationDB's RocksDB engine

## Context and problem

A *storage engine* is the part of FoundationDB that keeps data on disk. FoundationDB 8.0.1 offers several, and Tenax does not notice which one runs,
except by speed and by how it behaves when a disk is slow or full. Our test cluster uses `ssd`, the oldest one, built on SQLite. Nobody chose it on
purpose. From Milestone 4 on we publish measurements and break clusters. On which engine?

## Decision drivers

* Results should hold for the engine that people run in production.
* The engine should have people who look after it.

## Considered options

* **RocksDB** (`ssd-rocksdb-v1`)
* **SQLite** (`ssd`, the same as `ssd-2`)
* **Redwood** (`ssd-redwood-1`), FoundationDB's own newer engine

## Decision

We chose **RocksDB** for the fault tests and benchmarks from Milestone 4 on, because FoundationDB's developers run it in production and support it.

* Milestone 4 runs the KV and YCSB benchmarks on `ssd` as well, and publishes both.
* The local cluster in `compose.yaml` stays on `ssd` until then. No test before Milestone 4 depends on the engine.
* Every published result names the engine.

### Consequences

* Good, because our numbers and fault tests say something about real clusters.
* Bad, because RocksDB tidies up its files in the background, which can make single requests slow. Runs must be long enough to include that.
* Bad, because we have not tried it with the small memory limits of our containers. Milestone 4 has to find out.

### Confirmation

The fault tests and the benchmark runner of Milestone 4 create their clusters with this engine, and write its name into each result file.

## Pros and cons of the options

### SQLite

* Good, because it is what our experiments used so far, and the documentation still describes it first.
* Bad, because FoundationDB's list of features has no entry for it, and mentions it only as the slower engine next to Redwood.

### Redwood

* Good, because it is in production somewhere, and is said to be faster than SQLite.
* Bad, because it has no owner and is not used at Apple. The list says "Need a maintainer".

## More information

* [FoundationDB's feature status at 8.0.1](https://github.com/apple/foundationdb/blob/8.0.1/design/feature-status.md), and the
  [storage engines](https://apple.github.io/foundationdb/configuration.html#storage-engines).
* Tried on 2026-12-24 with the pinned image: `configure new single ssd-rocksdb-v1` creates a database, and one key was written and read back. Nothing more was tested.
  The log keeps its own engine, `ssd-2`, whichever storage engine is chosen.
* Look again when the comparison of Milestone 4 is there, or when FoundationDB changes its list. The variant `ssd-sharded-rocksdb` is still experimental.

# Milestone 9: Horizontal Write Scaling, Incremental Catalog & Batched Maintenance DML

[Back to the plan](README.md)

* Implement hot-range monitoring in `tenax-server` (combining FDB 8.0 boundary/metrics inspection with SQL-node write-rate telemetry).
* Implement **hash-salted / write-sharded indexes and primary keys** ([ADR-0011](../decisions/0011-hash-buckets.md)): opt-in syntax/storage parameter plus automatic hot-range advisory/re-bucketing via Milestone 8's online schema backfill, with `N`-way parallel merge-scans in `tenax-executor` preserving `ORDER BY` semantics.
* Measure catalog reloads with 10,000 tables, and add a log of changes if reading all schema keys is too slow ([ADR-0055](../decisions/0055-reload-only-changed-objects.md)).
* Add explicit batched auto-commit DML execution for bulk maintenance (`UPDATE`/`DELETE` outside explicit transactions when opted in or configured for bulk jobs), preserving strict atomicity for all explicit `BEGIN ... COMMIT` transactions.

## Exit criteria

* [ ] Metamorphic planner PBT passes for `HashSaltedScan(Q) ≡ SeqScan(Q)` across range predicates and `ORDER BY`.
* [ ] Sequential `SERIAL` insert benchmark demonstrates linear horizontal throughput scaling when hash-salted across storage servers compared to raw monotonic baseline.
* [ ] KV and TPC-C derived throughput is measured while adding nodes one at a time, each a container with the same CPU, memory and disk limits on the development machine, and the scaling curve is published.
* [ ] Reloading the catalog after one change passes multi-node Blood DST with <1 ms overhead on a 10,000-table schema.

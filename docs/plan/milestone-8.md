# Milestone 8: F1 Online Schema State Machine & Resumable Backfill

[Back to the plan](README.md)

* Implement the `ABSENT → DELETE_ONLY → WRITE_ONLY → PUBLIC` schema-change state machine ([ADR-0025](../decisions/0025-online-schema-changes.md)) in `tenax-catalog` and `tenax-server`, verified with `pkg/verify`.
* Implement durable DDL job state under `(db, "j", job_id)` with resumable, lease-protected range backfill workers in `tenax-server` so `CREATE INDEX`, `CREATE UNIQUE INDEX`, `ADD CONSTRAINT` (validated `CHECK`/`FOREIGN KEY`), and column default/rewrite backfills work cleanly on tables far larger than 10 MB without blocking live OLTP traffic.
* Handle backfill cancellation, unique-violation abort rollback (reverting `WRITE_ONLY → DELETE_ONLY → ABSENT` and range-clearing partial index keys), and worker crash failover.

## To decide with the owner

* A foreign key that is still being added checks, but does not cascade.

## Exit criteria

* [ ] `pkg/verify` proves zero state-machine safety violations across all interleavings of `ABSENT`/`DELETE_ONLY`/`WRITE_ONLY`/`PUBLIC`.
* [ ] Multi-node Blood DST (`std.Tape`-shrunk fault schedules) proves zero index-to-row divergence when `CREATE INDEX` and `ADD CONSTRAINT` run concurrently with random `INSERT`/`UPDATE`/`DELETE`, SQL-node crashes, and network partitions.
* [ ] Real-cluster test builds a unique secondary index online on a >1 GB live table under continuous writes with zero downtime and exact post-build consistency verification.
* [ ] An online index build during the TPC-C derived workload is added to the performance-under-faults benchmark, with its effect on throughput and latency published.

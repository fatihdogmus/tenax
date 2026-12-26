# Milestone 7.3: Phase 1 Benchmarks

[Back to Milestone 7](milestone-7.md)

* Run every benchmark in [docs/benchmarks](../benchmarks/README.md) that works by now (KV, YCSB, sysbench, TPC-C derived, `pgbench`) on a 3-node cluster.
* Run the first version of the [performance-under-faults benchmark](../benchmarks/README.md#5-performance-under-faults): baseline, disk stalls, network failures and node restarts, on at least five FDB machines (containers are fine on the development machine), with the TPC-C consistency checks afterwards.
* Run the same benchmarks against CockroachDB, YugabyteDB and PostgreSQL 18 on the development machine, one database at a time with the same limits. No milestone gate needs rented machines.
* Publish the baselines next to the CockroachDB and YugabyteDB reference numbers, explain the gaps, and propose performance targets to the owner. From here on, CI fails on a large regression against the previous commit.

## To decide with the owner

* Measure the fixed number of running statements under many conflicts ([ADR-0053](../decisions/0053-bounded-statement-queue.md)).

## Exit criteria

* [ ] The first performance-under-faults run passes: TPC-C consistency checks hold, no acknowledged commit is lost, and throughput recovers after every fault without intervention.
* [ ] Baselines for every Phase 1 benchmark are published, with commands and raw output.
* [ ] CI fails on a commit that was made much slower on purpose.
* [ ] The owner has set performance targets.

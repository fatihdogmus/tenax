# Milestone 7: Real-World Applications & Phase 1 Benchmarks

[Back to the plan](README.md)

* Run every benchmark in [BENCHMARKS.md](../BENCHMARKS.md) that works by now (KV, YCSB, sysbench, TPC-C derived, `pgbench`) on a 3-node cluster.
* Run the first version of the performance-under-faults benchmark (`docs/BENCHMARKS.md` Section 5): baseline, disk stalls, network failures and node restarts, on at least five FDB machines (containers are fine on the development machine), with the TPC-C consistency checks afterwards.
* Run the same benchmarks against PostgreSQL 18 and YugabyteDB on the development machine, one database at a time with the same limits. No milestone gate needs rented machines.
* Run the PostgreSQL backend test suites of Django and SQLAlchemy; triage every failure into `missing-tier-b-feature`, `optimistic-retry-app-assumption`, or `bug`.
* Deploy **Gitea** (Go) and **Keycloak** (Java), unmodified, and run end-to-end smoke suites. Install Keycloak's tables with its own SQL export (`migration-strategy=manual`), because its normal first start keeps a transaction open for about 11 seconds ([audit](../audit/application-sql.md#3-the-first-start-of-keycloak)). Try the export early: it is untested.
* Run **Temporal** (core database only), **Redmine** and **Nextcloud**, unmodified, with their own tests ([seven more applications](../choices.md#seven-more-applications)). Leave out what also fails on PostgreSQL.
* Restore a plain-format `pg_dump` of a Tier A schema from vanilla PostgreSQL 18 into Tenax (with chunked `COPY` enabled) and compare the contents.
* **Measure transaction lifetimes** in all these applications: how many transactions pass 1, 3 and 5 seconds, and how many fail with `40001`. PostgreSQL connections commonly sit idle inside open transactions, so many may have to [renew their snapshot](../transactions.md#renewing-the-snapshot). Count how many renewals fail, and how many ranges the largest transactions record. The owner uses this data to decide whether [long transactions](../future/long-transactions.md) should move earlier.
* Publish the baselines next to the CockroachDB and YugabyteDB reference numbers, explain the gaps, and propose performance targets to the owner. From here on, CI fails on a large regression against the previous commit.

## To decide with the owner

* Measure the fixed number of running statements under many conflicts ([ADR-0053](../decisions/0053-bounded-statement-queue.md)).

## Exit criteria

* [ ] The first performance-under-faults run passes: TPC-C consistency checks hold, no acknowledged commit is lost, and throughput recovers after every fault without intervention.
* [ ] Baselines for every Phase 1 benchmark are published, with commands and raw output.
* [ ] ORM suite pass rates and triage reports are committed to the scoreboard.
* [ ] Gitea and Keycloak, both unmodified, pass smoke flows.
* [ ] The tests of Temporal, Redmine and Nextcloud give the same results as on PostgreSQL 18. For Temporal, its load generator finishes and no workflow fails. Each difference is explained, and the owner accepts it.
* [ ] The `pg_dump` restore matches the source.
* [ ] The owner has the transaction-lifetime report and has set performance targets.

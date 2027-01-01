# Milestone 5.6: Everything Together

[Back to Milestone 5](milestone-5.md)

No new kind of SQL. This part runs what others wrote against all of Milestone 5 at once, and repairs what breaks.

* **Replay of real applications** ([climbing with agents](../testing.md#climbing-with-agents)): statements recorded from five applications run against Tenax and PostgreSQL, long before the applications themselves can. Record them between the application and PostgreSQL, as messages in the format of the wire scripts, because a server log has no parameters and no results. Which recordings may be committed is in [recordings count as code](../choices.md#recordings-count-as-code).
* **The main benchmarks** ([docs/benchmarks](../benchmarks/README.md#3-workloads)): `pgbench`, sysbench, the TPC-C derived workload with its consistency checks, and scan and write, with the runner of [Milestone 4.3](milestone-4.3.md). Record results; do not tune for them.
* **Show where the time goes.** Every benchmark run can also record, for Tenax:
  1. **The phases of a statement:** waiting in the queue, parsing, binding, planning, the wait for the read version, reads, computing, the commit and sending the answer. The server measures them itself, with their percentiles, and so cheaply that it can stay on during a benchmark.
  2. **Every function,** from samples of a build with symbols: how much processor time it takes, who calls it, and where tasks wait. Exact times of single calls only for chosen functions, because measuring all of them changes the result.
  3. **Memory:** which functions allocate and copy, for each kind of statement.
  4. **FoundationDB and the machines:** requests, bytes and conflicts of each statement, the load of each FoundationDB process, and processors, disks and network of each machine.
* **The rest of the borrowed scenarios and specs,** which no earlier part could run completely.
* **The faults of [Milestone 4.2](milestone-4.2.md) again,** now with indexes, foreign keys and sequences in the workload.

## To decide with the owner

* Measure how many conflicts changed nothing that the statement used, to see whether such transactions are worth saving.
* Measure whether handing over a contended [advisory lock](../transactions.md#advisory-locks) should become faster, compared with taking and releasing a lock that nobody else wants. The task of each server that watches for these locks rests for a short time while it still has a wait in its list, also one that was just granted, and learns of a new wait only afterwards. When a lock changes hands quickly, the watch for a wait is therefore often set after the lock was already granted. A `COMMIT` of a transaction that holds transaction-level advisory locks also answers only after a second small transaction has released them.
* Measure two kinds of query that read a large table whole, and decide where in the plan their repair belongs: a join with a view or a subquery in `FROM`, below which no table is looked up by key and above which the conditions are checked only after the join, and a correlated subquery or `LATERAL`.
* **Four ways to more speed.** Decide each one with numbers from three servers, because a wait for FoundationDB costs more there than on one machine.
  1. **Several watching tasks,** each with its own clients. One [watching task](../server.md#tasks) handles all sockets of a server, so it limits how many short statements that server can run, however many processors it has. The queue of statements, the limits, cancel requests and the shutdown must then work across all of them, in the simulation too. More servers help as well, without any change.
  2. **A single write begins at a version that the server already knows,** such as that of its last commit. That saves the wait for the read version. The commit still fails if anything that was read has changed. A statement that commits nothing proves nothing, so an error or "0 rows" must be repeated at a new version before the client sees it. This needs [automatic retry](milestone-3.2.md), an exception in [ADR-0044](../decisions/0044-view-at-first-statement.md) (the view of the data begins at the first statement), and an addition to [ADR-0045](../decisions/0045-retry-only-whole-transactions.md) (what may be repeated). [ADR-0015](../decisions/0015-always-strictly-serializable.md) stays as it is.
  3. **Reads that may be slightly old,** only for users who ask for them with a setting. It saves the same wait, but nothing checks such a read, so it can miss a change that was just committed. This would be an exception to ADR-0015.
  4. **Read a large table in several parts at once.** This needs more memory for each statement, and helps most when several storage servers share the work.

## Exit criteria

* [x] In the core files about joins, aggregates, subqueries, set operations, constraints, B-tree indexes and sequences, every core statement passes in order-aware mode, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [x] All borrowed scenarios pass in order-aware mode. YugabyteDB's three isolation specs, and PostgreSQL's own of groups 1 and 2 for which Phase 1 is enough, pass under the rules of [ADR-0060](../decisions/0060-judge-tenax-by-commit-order.md).
* [ ] The recorded statements of Gitea, Keycloak, Temporal, Redmine and Nextcloud replay against Tenax and PostgreSQL, and the scoreboard shows the rate for each application.
* [x] `pgbench` creates its tables (`pgbench -i -I dtp`), a script of ours loads the same rows in pieces, because `pgbench -i` loads them all in one transaction, which is [too large](../foundationdb.md#limits), and `pgbench` runs its TPC-B-like workload against a 4-node Tenax cluster, the smallest that keeps running with three copies when it loses a machine.
* [ ] sysbench OLTP and the TPC-C derived workload run unmodified at small sizes on the same cluster, and the TPC-C consistency checks pass.
* [ ] For each workload, a run shows the time of every phase of a statement and the functions that use the most processor time. The phases add up to the time that the client sees, except for the network, and measuring them slows no workload by more than the spread between runs.
* [ ] The [scan and write](../benchmarks/README.md#3-workloads) workload is measured, and the owner has the share of scanning transactions that commit, next to PostgreSQL's.
* [x] The fault schedules of Milestone 4.2 hold all invariants with the TPC-C derived workload, and the data checker finds nothing afterwards.

## After this part

**The full comparison with CockroachDB, YugabyteDB and PostgreSQL** ([how it is run](../benchmarks/others/README.md)) runs on real machines, because it is [too heavy for the development machine](../choices.md#one-development-machine). `testkit bench-cluster` puts all nodes on one machine, so it must first learn to use several. The results are committed.

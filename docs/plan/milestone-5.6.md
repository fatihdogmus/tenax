# Milestone 5.6: Everything Together

[Back to Milestone 5](milestone-5.md)

No new kind of SQL. This part runs what others wrote against all of Milestone 5 at once, and repairs what breaks.

* **Replay of real applications** ([climbing with agents](../testing.md#climbing-with-agents)): statements recorded from five applications run against Tenax and PostgreSQL, long before the applications themselves can. Record them between the application and PostgreSQL, as messages in the format of the wire scripts, because a server log has no parameters and no results. Which recordings may be committed is in [recordings count as code](../choices.md#recordings-count-as-code).
* **The main benchmarks** ([docs/benchmarks](../benchmarks/README.md#3-workloads)): `pgbench`, sysbench, the TPC-C derived workload with its consistency checks, and scan and write, with the runner of [Milestone 4.3](milestone-4.3.md). Record results; do not tune for them.
* **The rest of the borrowed scenarios and specs,** which no earlier part could run completely.
* **The faults of [Milestone 4.2](milestone-4.2.md) again,** now with indexes, foreign keys and sequences in the workload.

## To decide with the owner

* Measure how many conflicts changed nothing that the statement used, to see whether such transactions are worth saving.

## Exit criteria

* [ ] In the core files about joins, aggregates, subqueries, set operations, constraints, B-tree indexes and sequences, every core statement passes in order-aware mode, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [ ] All borrowed scenarios pass in order-aware mode. YugabyteDB's three isolation specs, and PostgreSQL's own of groups 1 and 2 for which Phase 1 is enough, pass under the rules of [ADR-0060](../decisions/0060-judge-tenax-by-commit-order.md).
* [ ] The recorded statements of Gitea, Keycloak, Temporal, Redmine and Nextcloud replay against Tenax and PostgreSQL, and the scoreboard shows the rate for each application.
* [ ] `pgbench` initializes and runs its TPC-B-like workload against a 3-node Tenax cluster.
* [ ] sysbench OLTP and the TPC-C derived workload run unmodified at small sizes on the same cluster, and the TPC-C consistency checks pass.
* [ ] The [scan and write](../benchmarks/README.md#3-workloads) workload is measured, and the owner has the share of scanning transactions that commit, next to PostgreSQL's.
* [ ] The fault schedules of Milestone 4.2 hold all invariants with the TPC-C derived workload, and the data checker finds nothing afterwards.

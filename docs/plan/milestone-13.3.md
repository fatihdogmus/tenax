# Milestone 13.3: Statistics & Planning by Cost

[Back to Milestone 13](milestone-13.md)

* **`ANALYZE`** writes PostgreSQL-compatible column statistics (null fraction, distinct count, MCVs, histograms) into FDB catalog tables (`pg_statistic`), and `CREATE STATISTICS` those over several columns. It reads a sample, because a large table cannot be read in one transaction. New statistics must not abort running transactions.
* **A cost-based optimizer** in `tenax-planner`, accounting for FDB network RTT, range-scan bandwidth, batched index lookups, hash-salt fanout, and join-order selectivity ([ADR-0027](../decisions/0027-rules-before-costs.md)).
* **Measured, not guessed:** the costs come from measurements on the development machine, and are settings.
* **Without statistics** the plans of Phase 1 stay, so that no query becomes slower by the upgrade alone.
* The [rule about errors](../execution.md#expressions-that-can-fail) holds for every plan that the optimizer may choose.

## Exit criteria

* [ ] Metamorphic planner PBT passes verifying `CostPlan(Q) ≡ SeqScan(Q)` across complex multi-join, subquery, and partitioned workloads, also with statistics that are old or wrong.
* [ ] Cost-based planner demonstrably outperforms Phase 1 rule-based plans on the TPC-H derived workload, and is no slower on the TPC-C derived one.

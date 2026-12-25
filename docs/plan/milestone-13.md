# Milestone 13: Cost-Based Planner, Statistics & Tier B Regression Climb (v1.0 Compatibility Gate)

[Back to the plan](README.md)

* Implement `ANALYZE` writing PostgreSQL-compatible column statistics (null fraction, distinct count, MCVs, histograms) into FDB catalog tables (`pg_statistic`).
* Upgrade `tenax-planner` to a cost-based optimizer accounting for FDB network RTT, range-scan bandwidth, batched index lookups, hash-salt fanout, and join-order selectivity.
* Execute the parallel agent regression climb across all remaining **Tier B** test files.

## Exit criteria

* [ ] **100% of Tier A + Tier B** passes in order-aware mode (serially and in parallel) with frozen expected files and an empty or owner-approved ledger.
* [ ] Metamorphic planner PBT passes verifying `CostPlan(Q) ≡ SeqScan(Q)` across complex multi-join, subquery, and partitioned workloads.
* [ ] Cost-based planner demonstrably outperforms Phase 1 rule-based plans on the TPC-H derived workload, and is no slower on the TPC-C derived one.

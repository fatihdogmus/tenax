# Execution

How queries are planned and run. This covers `tenax-planner` and `tenax-executor`.

Related: [foundationdb.md](foundationdb.md) for the thread rule that parallel reads must follow (D18), [testing.md](testing.md) for the planner property tests.

## D10. Closed-enum pull-based executor & phased planner

Write a pull-based Volcano executor using closed tagged enums (`enum Executor { SeqScan(...), IndexScan(...), HashJoin(...), ... }`)—respecting Blood's second-class closure rules while avoiding dynamic dispatch overhead—with query-scoped `std.mem.Arena` row batches so zero-copy slices stay clean without lifetime cascades. Pipeline and batch FDB point/range lookups concurrently via Blood structured concurrency (`scope`/`all`). Start with a rule-based planner in Phase 1; add table statistics (`ANALYZE` writing histograms/MCVs into FDB catalog stats tables) and cost-based join/access planning in Phase 3.

`tenax-executor` never calls FDB directly. It goes through the `TxnContext` methods of `tenax-txn`, so that [future/long-transactions.md](future/long-transactions.md) can be added underneath it.

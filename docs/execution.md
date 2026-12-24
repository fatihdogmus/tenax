# Execution

How queries are planned and run. This covers `tenax-planner` and `tenax-executor`.

Related: [foundationdb.md](foundationdb.md#the-client) for the thread rule that parallel reads must follow, [testing.md](testing.md) for the planner property tests.

## Executor

Record: [ADR-0037](decisions/0037-pull-based-executor.md)

The executor is a pull-based Volcano executor: each operator asks the one below it for the next rows. The operators are closed tagged enums (`enum Executor { SeqScan(...), IndexScan(...), HashJoin(...), ... }`), which respects Blood's second-class closure rules and avoids dynamic dispatch overhead. Row batches live in a query-scoped `std.mem.Arena`, so zero-copy slices stay clean without lifetime cascades. Pipeline and batch FDB point/range lookups concurrently via Blood structured concurrency (`scope`/`all`).

`tenax-executor` never calls FDB directly. It goes through the `TxnContext` methods of `tenax-txn`, so that [future/long-transactions.md](future/long-transactions.md) can be added underneath it ([ADR-0058](decisions/0058-long-transactions-later.md)).

## Planner

Record: [ADR-0038](decisions/0038-rules-before-costs.md)

Start with a rule-based planner in Phase 1; add table statistics (`ANALYZE` writing histograms/MCVs into FDB catalog stats tables) and cost-based join/access planning in Phase 3.

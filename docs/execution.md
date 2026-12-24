# Execution

How queries are planned and run. This covers `tenax-planner` and `tenax-executor`.

Related: [foundationdb.md](foundationdb.md#the-client) for the thread rule that parallel reads must follow, [testing.md](testing.md) for the planner property tests.

## Executor

Record: [ADR-0037](decisions/0037-pull-based-executor.md)

The executor is a pull-based Volcano executor: each operator asks the one below it for the next rows. The operators are closed tagged enums (`enum Executor { SeqScan(...), IndexScan(...), HashJoin(...), ... }`), which respects Blood's second-class closure rules and avoids dynamic dispatch overhead. Row batches live in a query-scoped `std.mem.Arena`, so zero-copy slices stay clean without lifetime cascades. All reads of a statement go through one [read queue](#the-read-queue).

`tenax-executor` never calls FDB directly. It goes through the `TxnContext` methods of `tenax-txn`, so that [future/long-transactions.md](future/long-transactions.md) can be added underneath it ([ADR-0058](decisions/0058-long-transactions-later.md)).

### The read queue

Record: [ADR-0092](decisions/0092-one-read-queue-per-statement.md)

* An operator **offers** a read (one key, or a range with a row and byte limit) with a tag that says where the answer belongs. Offering never waits. The queue says "accepted" or "full".
* An operator **takes** the next answer. This is the only place where a statement waits, and it waits in one task ([thread rule](foundationdb.md#the-client)).
* Answers come in the order of the requests if the operator asks for that, otherwise as they arrive.
* The number of reads under way starts small, or at the `LIMIT` if no filter lies between, and doubles when the statement had to wait.
* The queue has a budget in bytes. It estimates the size of an answer from earlier ones. The oldest read may always run, even over budget.
* Equal keys are read once. Closing an operator cancels its reads.
* Uncommitted writes of the transaction are merged when an answer is taken, not when the read is sent.
* The same applies to unique checks and foreign key checks: all of a statement run together, and the error is the one PostgreSQL would report first.

## Planner

Record: [ADR-0038](decisions/0038-rules-before-costs.md)

Start with a rule-based planner in Phase 1; add table statistics (`ANALYZE` writing histograms/MCVs into FDB catalog stats tables) and cost-based join/access planning in Phase 3.

# Execution

How queries are planned and run. This covers `tenax-planner` and `tenax-executor`.

Related: [foundationdb.md](foundationdb.md#the-client) for the thread rule that parallel reads must follow, [testing.md](testing.md) for the planner property tests.

## Executor

Record: [ADR-0037](decisions/0037-pull-based-executor.md)

The executor is a pull-based Volcano executor: each operator asks the one below it for the next rows. The operators are closed tagged enums (`enum Executor { SeqScan(...), IndexScan(...), HashJoin(...), ... }`), which respects Blood's second-class closure rules and avoids dynamic dispatch overhead. Row batches live in an `std.mem.Arena` that lasts for one batch. An operator that keeps a row longer, such as a sort or a hash table, copies it into its own memory. All reads of a statement go through one [read queue](#the-read-queue).

A statement can pause between two batches and go on later, in another task, for example when its [client reads slowly](foundationdb.md#slow-clients). While it is paused it exists only as data. Rows that were read ahead and never sent [cause no conflict](transactions.md#row-locks).

`tenax-executor` never calls FDB directly. It goes through the `TxnContext` methods of `tenax-txn`, so that [future/long-transactions.md](future/long-transactions.md) can be added underneath it ([ADR-0058](decisions/0058-long-transactions-later.md)).

### The read queue

Record: [ADR-0092](decisions/0092-one-read-queue-per-statement.md)

* An operator **offers** a read (one key, or a range with a row and byte limit) with a tag that says where the answer belongs. Offering never waits. The queue says "accepted" or "full".
* An operator **takes** the next answer. This is the only place where a statement waits, and it waits in one task ([thread rule](foundationdb.md#the-client)).
* Answers come in the order of the requests if the operator asks for that, otherwise as they arrive.
* The number of reads under way starts small, or at the `LIMIT` if no filter lies between, and doubles when the statement had to wait.
* The queue has a budget in bytes. It estimates the size of an answer from earlier ones. The oldest read may always run, even over budget.
* Equal keys are read once. Closing an operator cancels its reads.
* Uncommitted writes of the transaction are merged when an answer is taken, not when the read is sent. **Unique checks are the exception:** they look into the write buffer when the row is written, before its own entry is added. Only if the buffer says nothing does the answer from FoundationDB decide. Otherwise a row would find its own entry, or that of a later row ([ADR-0097](decisions/0097-checks-see-the-latest-write.md)).
* All unique and foreign key checks of a statement send their reads together. The view of the data is fixed, so sending early changes no answer.
* **The error is the one that PostgreSQL would report first.** For expressions inside a query that is only possible within the [rules of the planner](#expressions-that-can-fail). Every error has a position: the command, the row, and the step within the row (expressions, `NOT NULL`, `CHECK` by name, `ON CONFLICT`, unique indexes with the primary key first). Foreign keys come after all rows. An error is reported only when no earlier position can still fail. An error in a row that was computed ahead of need is kept with the row, and raised only if the row is needed.

## Planner

Record: [ADR-0038](decisions/0038-rules-before-costs.md)

Start with a rule-based planner in Phase 1; add table statistics (`ANALYZE` writing histograms/MCVs into FDB catalog stats tables) and cost-based join/access planning in Phase 3.

### Expressions that can fail

Record: [ADR-0111](decisions/0111-the-planner-causes-no-errors.md)

`CAST(val AS int)` fails on `'42.1'`. If the planner computes it before a join, it can fail on a row that the join would have removed. The *plain plan* of a query does the joins first, then `WHERE`, then the rest. **No other plan may fail where the plain plan succeeds.**

* An expression *can fail* unless all its functions are marked `proleakproof` in the catalog. Only one that cannot fail, and is not volatile, may move to where it sees more rows, such as below a join or out of a `CASE`.
* Within one `WHERE`, the conditions that cannot fail run first. The others follow in the order in which they were written.
* An expression whose value nobody needs is not computed, unless it is volatile. So Tenax may succeed where PostgreSQL fails.
* **Constants follow PostgreSQL,** which computes them while planning. `CASE WHEN x > 0 THEN x ELSE 1/0 END` fails even if `x` is always positive, but `CASE WHEN 1=0 THEN 1/0 ELSE 1 END` does not, because that branch can never be reached.

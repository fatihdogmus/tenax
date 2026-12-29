# Execution

How queries are planned and run. This covers `tenax-plan`, `tenax-builtins`, `tenax-planner` and `tenax-executor`.

Related: [foundationdb.md](foundationdb.md#the-client) for the thread rule that parallel reads must follow, [testing.md](testing.md) for the planner property tests.

## From the statement to its rows

The binder makes a *bound statement*, the planner turns it into a *plan*, and the executor runs the plan. All three are data of `tenax-plan`.

* **Every column has one number in the whole statement:** a column of a table, a computed target, the output of an aggregate. Expressions name columns only by this number, before and after planning. Each operator lists the numbers that it puts out. Only the executor turns them into places in a row, once, when it opens the plan.
* **A call names its function by OID,** together with what the row in `pg_proc` says about strictness, volatility and `proleakproof`. The binder copies this from the catalog of the transaction ([ADR-0054](decisions/0054-transaction-keeps-its-catalog.md)). `tenax-builtins` finds the code for the OID once, when the expression is made ready.
* **Expressions are evaluated in `tenax-builtins`,** because both the executor and the planner need it: the planner computes [constants](#expressions-that-can-fail).
* A query's sources are tables, `VALUES` lists, functions that return rows and subqueries. A subquery is planned into an ordinary operator tree in place, and a function that returns rows is a `FunctionRows` operator that makes its rows in batches like any other operator.

| To add | Write | And add it to |
|---|---|---|
| An operator | One file in `pkg/plan/operators/` with its data, one in `pkg/executor/operators/` with its code | The two files named `operator.blood` in these folders, with their enums and matches, and the planner, which chooses it |
| A kind of statement | One file in each of `pkg/plan/statements/`, `pkg/binder/statements/` and `pkg/planner/` | `plan.StatementBody`, and `bind` in `pkg/binder/bind.blood` |
| A function | Its code and its OID in the file of its group in `pkg/builtins/functions/` | Nothing. A new group also goes into `builtins.Body` |

## Executor

Record: [ADR-0026](decisions/0026-pull-based-executor.md)

The executor is a pull-based Volcano executor: each operator asks the one below it for the next rows. The operators are closed tagged enums (`enum Executor { SeqScan(...), IndexScan(...), HashJoin(...), ... }`), which respects Blood's second-class closure rules and avoids dynamic dispatch overhead. All reads of a statement go through one [read queue](#the-read-queue).

**A batch owns its memory** and is moved from operator to operator. Its values are reached only through its functions, as views.

* An operator that lets rows through, such as a filter or a limit, marks them in the batch and passes it on. Only one that makes new rows, or keeps rows, copies.
* A batch ends at a number of rows or of bytes, whichever comes first. A single row that is larger still fits.
* **An error ends the batch.** It holds the good rows before the error, and then the error. A limit that has enough rows drops it, so the answer is the same as row by row.
* **A batch without rows is not the end.** The end is said separately. So an operator that finds nothing, or first reads everything, hands on empty batches, and the statement can pause or be cancelled in between.
* Whoever asks for rows says how many it can use at most. Nothing is computed for rows beyond that.
* **A filter may read ahead of what it is asked for,** or `LIMIT 1` would fetch the table row by row. It asks the scan below for as many rows as it has just dropped in a row, so it reads at most about twice the rows it needs. Those rows are part of what the transaction has read: a change to one of them is a conflict. A filter that can fail or is volatile, or that has no scan directly below it, never reads ahead.
* **An operator that keeps rows says how many bytes they take,** in `Execution.held_bytes`. After each batch the server [reserves](server.md#the-memory-of-statements) that much. So such an operator must hand on a batch, even an empty one, for each batch that it takes in.

A statement can pause between two batches and go on later, in another task, for example when its [client reads slowly](foundationdb.md#slow-clients). While it is paused it exists only as data. What was read for a half-read portal or cursor counts as read by its transaction only up to the last row sent or passed by `MOVE`, if its plan is one scan with only filters, projections and limits above it. Every other plan counts all that it read.

* **A `NestedLoop` reads its inner side once** and keeps those rows like a sort, counted in the memory of the statement. It reads no inner row when the outer side has none, holds at most one batch of the outer side, walks the inner rows for every outer batch, and gives batches no larger than asked for.
* **A `LateralJoin` runs its inner side for each outer row,** with the outer columns replaced by that row's values, and keeps the inner rows like a subquery when it can. With `LEFT`, an outer row without a match gets one row of NULLs.

### Statements that write

Records: [ADR-0020](decisions/0020-write-buffer.md), [ADR-0062](decisions/0062-checks-see-the-latest-write.md)

* **A writing operator passes on the rows it has written.** How many come out is the number in the command tag, and `RETURNING` is an ordinary projection above it.
* **The plan is always read to its end** before the transaction commits. So nothing that could stop early, such as a limit, may stand above a writing operator.
* **The number of the command belongs to the execution.** It takes the number when it opens the plan. Every scan of the plan reads what earlier commands wrote, so `INSERT INTO t SELECT ... FROM t` never sees its own rows.
* **The operator checks each row itself,** in PostgreSQL's order: `NOT NULL`, then the keys, then it writes. The key checks see the latest write, also of the same statement.
* **An operator that changes stored rows learns from the scan where they are:** the key of the row and its number of pieces are two more columns of the scan. So each piece goes, also those that the statement does not read.
* **If the statement fails or is given up,** closing the execution takes back everything it has written.

`tenax-executor` never calls FDB directly. It goes through the `TxnContext` methods of `tenax-txn`, so that [future/long-transactions.md](future/long-transactions.md) can be added underneath it ([ADR-0040](decisions/0040-long-transactions-later.md)).

### The read queue

Record: [ADR-0057](decisions/0057-one-read-queue-per-statement.md)

* An operator **offers** a read (one key, or a range with a row limit) and gets a number that says where the answer belongs. Offering never waits for an answer. The queue says "accepted" or "full".
* An operator **takes** the next answer. This is the only place where a statement waits for answers, and it waits in one task ([thread rule](foundationdb.md#the-client)).
* Answers come in the order of the requests if the operator asks for that, otherwise as they arrive. Then it first learns which request was answered.
* **The queue belongs to the statement.** All its operators share it, also the inner side of a `LateralJoin`. The reads of another open portal do not count.
* The number of reads under way of a scan starts small, or at the `LIMIT` if no filter lies between, and doubles when the statement had to wait. The checks of keys are limited by the batch and the budget only.
* **The queue has a budget in bytes** (`Sizes.read_bytes`). A read under way counts with the size that the operator's earlier answers suggest, and an answer with its real size until it is handed over. An answer that is larger than expected and does not fit is dropped and read again later.
* **An operator without an open read may always start one,** even over budget. So a row larger than the budget is still read, and the queue never holds more than the budget and one read for each operator. A page that is read ahead needs room. Without it the scan goes on and asks for the page when it needs it.
* The reads that go out [with the view of the data](transactions.md#isolation-and-the-view-of-the-data) share the same budget.
* Closing an operator cancels its reads. Equal keys are not merged: that comes with the index lookups of [Milestone 5](plan/README.md).
* The single reads of sequences and of the catalog do not go through the queue.
* Uncommitted writes of the transaction are merged when an answer is taken, not when the read is sent. **Unique checks are the exception:** they look into the write buffer when the row is written, before its own entry is added. Only if the buffer says nothing does the answer from FoundationDB decide. Otherwise a row would find its own entry, or that of a later row ([ADR-0062](decisions/0062-checks-see-the-latest-write.md)).
* The unique checks of a batch, and the foreign key checks behind the last row, send as many reads together as the queue accepts, take the oldest answer and send the next. The view of the data is fixed, so sending early changes no answer.
* **The error is the one that PostgreSQL would report first.** For expressions inside a query that is only possible within the [rules of the planner](#expressions-that-can-fail). Every error has a position: the command, the row, and the step within the row (expressions, `NOT NULL`, `CHECK` by name, `ON CONFLICT`, unique indexes with the primary key first). Foreign keys come after all rows. An error is reported only when no earlier position can still fail. An error in a row that was computed ahead of need is kept with the row, and raised only if the row is needed.

## Planner

Record: [ADR-0027](decisions/0027-rules-before-costs.md)

Start with a rule-based planner in Phase 1; add table statistics (`ANALYZE` writing histograms/MCVs into FDB catalog stats tables) and cost-based join/access planning in Phase 3.

### Reading by primary key

* **A comparison of a key column with a constant becomes a range of keys** if it cannot fail and compares as the key is sorted. It then leaves the filter. The range covers the leading key columns that are compared with `=` or `IN`, and a lower and an upper bound on the next one.
* **`IN` becomes one range for each different value,** in the order of the key, and `a IN (1, 2) AND b IN (3, 4)` becomes four. `NULL` and values that no key can hold give no range. Nothing between two ranges is read, so nothing there can cause a conflict.
* **The ranges of a statement have a limit in bytes, not in number,** because FoundationDB refuses a transaction whose conflict ranges are too large, and long keys fill it sooner than short ones. The limit leaves most of that room to the rest of the transaction. A list beyond it is read as one range from its smallest to its largest value and stays in the filter. Then a write to any key in between is a conflict too.
* **The constants of an `IN` list are sorted once per statement** by the comparison function of the list itself, and each row searches in them. So a long list costs a row hardly more than a short one. They count as constants of the statement. Items that are not constant are compared one by one for each row.
* **A scan of many ranges reads several of them at the same time,** but no more than it still needs rows. It doubles that number, up to a fixed limit, when ranges turn out to be empty or more rows are asked for. A range that was read ahead and not needed causes no conflict.
* **A `LIMIT` makes the first page of every range as short as the rows it still needs,** those of the `OFFSET` included. That is a guess, never a reason to stop: a row can lie in several entries, and the transaction can have deleted rows itself. If rows are missing, whole pages follow. The guess passes through a projection. It does not pass through a filter, a sort or a projection with a volatile function, so `LIMIT 1` above a filter reads whole pages.
* A constant outside the type of the column, such as `3000000000` for an `int4`, is no error. The condition holds for every row or for none.
* **An `ORDER BY` that the key already gives needs no sort.** A key column fixed to one value may be missing from it or stand anywhere in it. Backwards the scan reads the same ranges, last to first.
* `ORDER BY id NULLS FIRST` still sorts, although a key holds no NULL.
* **`enable_indexscan = off` turns the use of keys off:** the whole table is read, filtered and sorted. The planner property tests compare such plans with the usual ones.

### Joining tables

* **Sources keep the written order, and the first one is outermost.** `FROM` with several tables and inner joins becomes a `NestedLoop` operator.
* **One exception: a `LATERAL` item is joined before a table that only it gives a key.** Otherwise each pair of rows before it would run it again. It moves only if it [cannot fail](#expressions-that-can-fail) and is not volatile, because it then runs for rows that the table would have removed.
* **Each condition that uses one source and cannot fail is checked at that source,** and can narrow its key ranges there. Inner join conditions are joined to `WHERE` with `AND`. All other conditions run above the join, in the written order.
* **A condition of an inner key with an outer column stays a filter.** There are no statistics yet.
* **`ORDER BY` skips the sort for a key only when the query reads one source.**

### Tests for NULL

* **`IS NULL` on a `NOT NULL` column is false, and `IS NOT NULL` is true,** in the places where PostgreSQL knows it: a part of the top `AND` of a `WHERE`, or every part of an `OR` directly in it. It is decided after the constants are computed, so an error in a constant beside it stays.
* If this leaves no row, the plan reads no table, and an open portal does not keep others from dropping the table.
* **Such a plan is right only for the table as it is.** Execute checks the tables of a plan that reads them. A plan that reads none is checked when the portal is bound, because PostgreSQL has decided by then and the table may be dropped before Execute.

### Expressions that can fail

Record: [ADR-0073](decisions/0073-the-planner-causes-no-errors.md)

`CAST(val AS int)` fails on `'42.1'`. If the planner computes it before a join, it can fail on a row that the join would have removed. The *plain plan* of a query does the joins first, then `WHERE`, then the rest. **No other plan may fail where the plain plan succeeds.**

* An expression *can fail* unless all its functions are marked `proleakproof` in the catalog. Only one that cannot fail, and is not volatile, may move to where it sees more rows, such as below a join or out of a `CASE`.
* Within one `WHERE`, the conditions that cannot fail run first. The others follow in the order in which they were written. The first one that is false or NULL ends the row, so a later one cannot fail for it. An `AND` deeper inside an expression goes on after NULL, as in PostgreSQL.
* An expression whose value nobody needs is not computed, unless it is volatile. So Tenax may succeed where PostgreSQL fails.
* **A column of a subquery that nobody reads is not computed,** unless the subquery needs it itself, or it is volatile or returns rows. `EXISTS` computes none of its targets, volatile ones included, as in PostgreSQL. A constant of a simple subquery or a one-row `VALUES` takes its column's place where the query around it uses it, unless an outer join can make it NULL.
* **What PostgreSQL computes on its own stays whole.** A `WITH` query that is `MATERIALIZED`, read more than once without `NOT MATERIALIZED`, recursive or volatile computes every column and gives no constant. A subquery with its own `WITH` gives no constant. Tenax does not count how often the `WITH` query of an `INSERT`, `UPDATE` or `DELETE` is read, so unless the query says `NOT MATERIALIZED`, it takes no constant from it either. `UNION ALL` leaves columns out of its members only if their types are the same, and a member that PostgreSQL merges into the query still has its constants computed.
* **Constants follow PostgreSQL,** which computes them while planning. `CASE WHEN x > 0 THEN x ELSE 1/0 END` fails even if `x` is always positive, but `CASE WHEN 1=0 THEN 1/0 ELSE 1 END` does not, because that branch can never be reached.
* **The query of an `INSERT` is merged with the casts to the columns,** as PostgreSQL does it, unless it has a limit, an order or a volatile target. So a constant that does not fit fails even if the query gives no rows, and constants fail in the order of the table's columns. Several rows of `VALUES` are computed in the written order.
* **A long parameter is stored once per statement,** however often the statement uses it. Parameters of more than a few bytes stay parameters in the plan, and the executor compares them where they lie. Otherwise one parameter of 1 MB that is used 6,400 times fills the memory of the server. For key ranges and the order of a scan they count as constants.
* **Only memory that is held at the same time counts against the limit of a statement.** What a function needs for one row is free again for the next, so a filter may read any number of rows. Constants computed for the plan, values that wait inside an expression or an unfinished row, and the rows of a sort each have to fit into `tenax.result_buffer`. One long value may be used even if it alone is larger.

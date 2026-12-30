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

A statement can pause between two batches and go on later, in another task, for example when its [client reads slowly](foundationdb.md#slow-clients). While it is paused it exists only as data. What was read for a half-read portal or cursor counts as read by its transaction only up to the last row sent or passed by `MOVE`, if its plan is one scan of the table's own keys with only filters, projections and limits above it. Every other plan, also a scan of an index, counts all that it read.

* **A `NestedLoop`, a `HashJoin` and a `MergeJoin` join two inputs** as an inner, left, full, semi or anti join. They give batches no larger than asked for, count what they keep in the memory of the statement, and, except for a full join, read no inner row when the outer side has none. A `NestedLoop` reads its inner side once, keeps all of it and compares every pair. A `HashJoin` reads its inner side once into a table by key and compares only rows with equal keys; a semi or anti join without a further condition keeps only the keys. If a key has to be computed and that fails for a row, the row is compared with every row of the other side, so the join fails only where a `NestedLoop` would. Both hold at most one batch of the outer side, unless the join [may keep either side](#joining-tables). A `MergeJoin` needs both inputs in the order of the keys, and keeps one batch of each side and the inner rows of the current key.
* **A `LateralJoin` runs its inner side for each outer row,** with the outer columns replaced by that row's values, and keeps the inner rows like a subquery when it can. With `LEFT`, an outer row without a match gets one row of NULLs.
* **A `WITH` query that writes, or that is read more than once, is computed once.** `SharedQueries` holds these queries, and each `SharedRows` below it reads the rows of one of them at its own speed. Rows are computed when a reader first needs them, and kept until the end. A query that is read more than once with `NOT MATERIALIZED` is computed for each reader, unless it is volatile or recursive.
* **An `IndexScan` counts as read the part of its ranges up to the last entry it took, and every row it looked up.** If the read already showed that no entry follows, the part goes to the end of the range. It takes no more entries than rows are asked for. If the entries hold every column as it was stored, it can answer from them alone, and then a change to another column is no conflict. A row and its entries are always written together, so an entry without its row is damaged data.

### Statements that write

Records: [ADR-0020](decisions/0020-write-buffer.md), [ADR-0062](decisions/0062-checks-see-the-latest-write.md)

* **A writing operator passes on the rows it has written.** How many come out is the number in the command tag, and `RETURNING` is an ordinary projection above it.
* **The plan is always read to its end** before the transaction commits. So nothing that could stop early, such as a limit, may stand above a writing operator. A `WITH` query that writes is the exception: when the main query has no more rows, `SharedQueries` runs every such query to its end, the last one first, as PostgreSQL does.
* **The number of the command belongs to the execution.** It takes the number when it opens the plan. Every scan of the plan reads what earlier commands wrote, so `INSERT INTO t SELECT ... FROM t` never sees its own rows.
* **The operator checks each row itself,** in PostgreSQL's order: `NOT NULL`, then the keys, then it writes. The key checks see the latest write, also of the same statement.
* **`COPY` checks all rows of a batch before it writes the first one.** So a `CHECK` that a later line breaks is reported before a duplicate key in an earlier line. An error while writing, also in the expression of an index, names the line without its text. Both are as in PostgreSQL.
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
* Closing an operator cancels its reads. Equal keys are not merged. An index scan over several ranges that may overlap looks up each row once, and the keys that it keeps for that count in the memory of the statement. So do the keys that an index scan [sorts for an `UPDATE`](#reading-by-a-key-or-an-index).
* The single reads of sequences and of the catalog do not go through the queue.
* Uncommitted writes of the transaction are merged when an answer is taken, not when the read is sent. **Unique checks are the exception:** they look into the write buffer when the row is written, before its own entry is added. Only if the buffer says nothing does the answer from FoundationDB decide. Otherwise a row would find its own entry, or that of a later row ([ADR-0062](decisions/0062-checks-see-the-latest-write.md)).
* The unique checks of a batch, and the foreign key checks behind the last row, send as many reads together as the queue accepts, take the oldest answer and send the next. The view of the data is fixed, so sending early changes no answer.
* **The error is the one that PostgreSQL would report first.** For expressions inside a query that is only possible within the [rules of the planner](#expressions-that-can-fail). Every error has a position: the command, the row, and the step within the row (expressions, `NOT NULL`, `CHECK` by name, `ON CONFLICT`, unique indexes with the primary key first). Foreign keys come after all rows. An error is reported only when no earlier position can still fail. An error in a row that was computed ahead of need is kept with the row, and raised only if the row is needed.

## Planner

Record: [ADR-0027](decisions/0027-rules-before-costs.md)

Start with a rule-based planner in Phase 1; add table statistics (`ANALYZE` writing histograms/MCVs into FDB catalog stats tables) and cost-based join/access planning in Phase 3.

### Reading by a key or an index

* **The planner compares the primary key and every index of the table by fixed rules.** The first rule that tells two of them apart decides:
  1. All columns of a unique key are fixed to one value, the primary key before others.
  2. More leading columns are fixed by `=`, `IN` or `IS NULL`.
  3. There is a range on the column behind them.
  4. It gives the `ORDER BY`, forwards or backwards.
  5. No row must be looked up: the table itself, or an index that holds every column that is needed.
  6. The primary key, then the index with the smallest OID.
* **An index that only gives the order is used if there is a `LIMIT` or no row must be looked up.** Otherwise reading the table once and sorting it is cheaper than one lookup for each row.
* **An index that neither narrows the read nor gives the order is not used.** With `enable_seqscan = off` it is.
* **A comparison of a key column with a constant becomes a range of keys** if it cannot fail and compares as the key is sorted. It then leaves the filter. The range covers the leading key columns that are compared with `=` or `IN`, and a lower and an upper bound on the next one. An ordinary index goes on with the columns of the primary key.
* **`IS NULL` is an equality in an index,** and a comparison never reaches the entries with NULL. `IS NOT NULL` and `<>` give no range.
* **Some conditions narrow the read and stay in the filter,** because the range holds more rows than they do: `(a, b) < (1, 2)`, `LIKE 'abc%'`, `starts_with` and `OR`. `LIKE` on `char(n)` gives no range.
* **`OR` reads one range or more for each arm,** if every arm narrows the primary key or an index. The arms can use different indexes, and each row comes once.
* **`UPDATE`, `DELETE` and row locks find their rows in the same way,** and always look the rows up. Their reads see only what earlier commands wrote, so an `UPDATE` never meets an entry that it has moved.
* **Each child table of an inheritance set uses its own key and indexes.**
* **`IN` becomes one range for each different value,** in the order of the key, and `a IN (1, 2) AND b IN (3, 4)` becomes four. `NULL` and values that no key can hold give no range. Nothing between two ranges is read, so nothing there can cause a conflict.
* **The ranges of a statement have a limit in bytes, not in number,** because FoundationDB refuses a transaction whose conflict ranges are too large, and long keys fill it sooner than short ones. The limit leaves most of that room to the rest of the transaction. A list beyond it is read as one range from its smallest to its largest value and stays in the filter. Then a write to any key in between is a conflict too.
* **The constants of an `IN` list are sorted once per statement** by the comparison function of the list itself, and each row searches in them. So a long list costs a row hardly more than a short one. They count as constants of the statement. Items that are not constant are compared one by one for each row.
* **A scan of many ranges reads several of them at the same time,** but no more than it still needs rows. It doubles that number, up to a fixed limit, when ranges turn out to be empty or more rows are asked for. A range that was read ahead and not needed causes no conflict.
* **A `LIMIT` makes the first page of every range as short as the rows it still needs,** those of the `OFFSET` included. That is a guess, never a reason to stop: a row can lie in several entries, and the transaction can have deleted rows itself. If rows are missing, whole pages follow. The guess passes through a projection. It does not pass through a filter, a sort or a projection with a volatile function, so `LIMIT 1` above a filter reads whole pages. A `LIMIT` or `OFFSET` that uses a subquery gives no such guess and no top-N sort.
* A constant outside the type of the column, such as `3000000000` for an `int4`, is no error. The condition holds for every row or for none.
* **An `ORDER BY` that the key already gives needs no sort.** A key column fixed to one value may be missing from it or stand anywhere in it. Backwards the scan reads the same ranges, last to first.
* **A row written in `ORDER BY` becomes one sort key for each field,** so an index on `(a, b)` also serves `ORDER BY (a, b)`. `NULLS FIRST` and `NULLS LAST` mean the row itself, which is never NULL, so they do not change where its NULL fields stand. A field of a type without an order is refused at once. PostgreSQL fails only when it has to compare two such fields.
* A unique index can hold several entries with NULL, so it settles the order of the columns behind it only if its own columns are `NOT NULL`.
* `ORDER BY id NULLS FIRST` still sorts, although a primary key holds no NULL.
* **A comparison of a key column with a scalar subquery that uses no outer column and is not volatile reads the subquery once, before the table, and takes its value like that of a parameter,** so a change to the rows of the subquery is a conflict even if the table is empty, and if the subquery fails, the table is read without that range and the error appears only when a row reaches the condition.
* **`enable_indexscan = off` turns the use of keys and indexes off:** the whole table is read, filtered and sorted. `enable_indexonlyscan = off` looks up every row. The planner property tests compare such plans with the usual ones.
* **An index on an expression serves conditions and `ORDER BY` on the same expression.** Both are simplified first, so `lower('A' || 'b')` and `lower('Ab')` are the same.
* **An index is used whatever order its rows come in** ([ADR-0080](decisions/0080-no-row-order-without-order-by.md)). An `UPDATE` that changes a unique key computes and writes its rows in the order of the table's key, because `SET id = id - 1` succeeds or fails by that order. If its index gives another order, the index scan sorts the keys of the rows before it looks the rows up. Only `UPDATE ... FROM` sorts rows: the joined rows, with only the columns that the write needs.
* **A partial index is used only if its predicate follows from the filter of its table.** The parameters of the statement count as constants. A condition that is checked later, above an outer join, does not count. The proof has a fixed number of steps. If that is not enough, for example for several long `IN` lists together, the index is not used.
* **A part of the filter that follows from the predicate leaves the filter** when only this index is read, because all its entries satisfy it. Its columns are then not needed either.
* **A partial index that needs no lookup is used even without a condition on its key,** because it is shorter than the table. If two indexes are equal in every other way, the partial one wins.

### Joining tables

There are no statistics yet, so fixed rules decide. None of them applies to the [plain plan](#expressions-that-can-fail).

* **The most restricted source comes first:** one whose whole key is fixed, then one with a range of keys, then one with another condition of its own. An index counts like the primary key: a unique one whose columns are all fixed gives one row, and any other that narrows the read, or a partial one that may be used, counts as a range of keys. Next comes the most restricted source that has an equality with those already joined, and only without one any other source. The written order decides between equals.
* **A source that can fail or is volatile is not read before the sources written before it,** because one of them may have no rows. A `LATERAL` item comes after the sources that it uses, and before a table that only it gives an equality. Otherwise each pair of rows before it would run it again.
* **The written order of a join is never kept for the sake of the order of rows** ([ADR-0080](decisions/0080-no-row-order-without-order-by.md)), also not in `UPDATE ... FROM`, where a row that is met several times takes one of its possible values.
* **Each condition that [cannot fail](#expressions-that-can-fail) is checked once, at the lowest join that has its columns.** One that uses a single source is checked there and can narrow its key ranges. Inner join conditions are joined to `WHERE` with `AND`. All other conditions run above the joins, in the written order.
* **No condition moves to a side that an outer join fills with NULLs.** A condition in the `ON` of a `LEFT JOIN` moves only to its right side.
* **An equality of two columns is a key of the join,** if the types can be compared by their stored keys. That comparison cannot fail, so the equality moves like a condition that cannot fail, whatever its function is marked as. With a key, two sides that are already sorted by it are merged, and all others are hashed. Only the primary key counts as sorted: a side that is read through another index is hashed. An equality with an outer column never becomes a range of keys.
* **An equality of expressions, or of two different types, gives computed keys** if no equality of columns is there, each side reads only its own columns, and neither is volatile or uses a subquery. The narrower type is cast as PostgreSQL casts it. Computed keys only choose which pairs are compared: the equality itself stays where the rules above put it, also above the join, and is checked again. Without any key, a `NestedLoop` compares every pair.
* **A comparison without a clear collation reports that when it runs.** So it is no key and does not move. An equality that reads another type as `char(n)` needs computed keys, because its stored key would keep the blanks.
* **A hash join of every kind keeps the side that ends first,** if neither side can fail. For every kind but an inner join, a volatile condition keeps the inner side. It reads a batch from the side of which it holds fewer bytes, until one side ends, and hashes that one. An empty outer side ends every join except a full join; an empty inner side ends an inner or semi join, while a left, anti or full join goes on and gives every outer row. A semi or an anti join that keeps the outer side stops reading the inner side once every kept row that can match has found a partner. At the end of the other side it gives the kept rows that matched none: in a full join, and in a left or anti join that keeps its outer side. The rows of both sides count as memory meanwhile. If they do not fit together it keeps one side alone, then the other, and fails with `53200` only if neither fits. The choice depends on the rows alone, never on which answer comes first. Below a `LIMIT` without a sort or grouping, in a subquery expression, in a shared `WITH` query, below a merge join, and where an `UPDATE` that changes a unique key reads its table first, the join keeps its inner side. `NOT IN` is no such join, because a NULL in it makes its answer NULL.
* **An outer join becomes an inner or a left join exactly where PostgreSQL makes one of it,** when a condition above it, or in the `ON` of a join above it, can only be true for a row with a value from the side filled with NULLs. The same rule decides which `FULL JOIN` and which `FOR UPDATE` is refused. So a written `coalesce(x, false)` does not count but `x IS TRUE` does, and an `EXISTS` counts only where PostgreSQL makes a semi join of it. A condition also enters a subquery in `FROM` that PostgreSQL pulls up, and the query of an `IN`. Widening this rule would accept queries that PostgreSQL refuses. A condition also comes from a `HAVING`, and enters other subqueries and set operations where PostgreSQL pushes it down. It is not derived from two others (`a = b` and `b = 1`), so there Tenax refuses a `FULL JOIN` that PostgreSQL runs.
* **A `FULL JOIN` is refused exactly where PostgreSQL refuses it.** Unless its condition is constant, it needs a comparison between its two sides whose operator can hash a join in `pg_operator`, or only comparisons that can merge one. A `WHERE` that is always false spares it only if the join is all that the query reads. A correlated `EXISTS` that stays a subquery is also planned, as in PostgreSQL, without its hashable comparisons with the row around it, and refused if that plan is. PostgreSQL also takes such a comparison out of an `OR` whose branches all repeat it, which Tenax does not, so there Tenax runs a join that PostgreSQL refuses. If that comparison is no key for Tenax, a `NestedLoop` runs it.
* **`IN`, `EXISTS` and `NOT EXISTS` become semi and anti joins** if they are a whole part of the top `AND` of `WHERE`, give a key, computed or not, and the rows of the inner side can be read without an error. A condition of the inner query that can fail is checked last, with the pair. Everything else stays a subquery, also `NOT IN`, because a NULL in it makes its answer NULL. An uncorrelated `IN` or `= ANY` that stays a subquery hashes its inner values into a set from the second distinct outer key on, and falls back to running the subquery again if building the set fails or runs out of memory.
* **A volatile subquery without an outer column runs once,** as in PostgreSQL. One with an outer column runs for each row, and its answers are not kept.
* **A subquery in a join condition** is never moved by the rules above, and a part that uses one keeps its place among the parts that can fail. An inner join checks its part above the join, so an `EXISTS` there can still become a semi join. A left or full join computes each subquery over the side whose columns it uses, so it becomes a column of that side, and keeps the part at the join. A left join runs as a lateral join when a subquery uses both sides; a full join refuses one.
* **`enable_hashjoin`, `enable_mergejoin` and `enable_nestloop` turn a kind of join off,** but never make a query impossible: without an equality only a `NestedLoop` is left, and if nothing is allowed, the sides are hashed.
* **`ORDER BY` skips the sort for a key only when the query reads one source.**
* **A subquery in `LIMIT` or `OFFSET`** is computed first over one row, and its value enters the limit as an outer column. It gives no top-N limit and no key page shortcut. `NULL` means no limit; a negative value gives PostgreSQL's error, and so does a scalar subquery with more than one row.

### Tests for NULL

* **`IS NULL` on a `NOT NULL` column is false, and `IS NOT NULL` is true,** in the places where PostgreSQL knows it: a part of the top `AND` of a `WHERE`, or every part of an `OR` directly in it. It is decided after the constants are computed, so an error in a constant beside it stays.
* If this leaves no row, the plan reads no table, and an open portal does not keep others from dropping the table.
* **Such a plan is right only for the table as it is.** Execute checks the tables of a plan that reads them. A plan that reads none is checked when the portal is bound, because PostgreSQL has decided by then and the table may be dropped before Execute.

### Expressions that can fail

Record: [ADR-0073](decisions/0073-the-planner-causes-no-errors.md)

`CAST(val AS int)` fails on `'42.1'`. If the planner computes it before a join, it can fail on a row that the join would have removed. The *plain plan* of a query does the joins first, then `WHERE`, then the rest. **No other plan may fail where the plain plan succeeds for every order of its rows.** Without `ORDER BY`, a query promises no order ([ADR-0080](decisions/0080-no-row-order-without-order-by.md)), so a `LIMIT`, an `IN` or an `EXISTS` that stops early may stop at another row. The generated tests judge this: a plan may fail only if the plain plan fails too when it reads all rows (the query without its `LIMIT`, with `IN` and `EXISTS` over all inner rows), and the rows that a `LIMIT` picks must be rows of the query without it.

* An expression *can fail* unless all its functions are marked `proleakproof` in the catalog. Only one that cannot fail, and is not volatile, may move to where it sees more rows, such as below a join or out of a `CASE`.
* Within one `WHERE`, the conditions that cannot fail run first. The others follow in the order in which they were written. The first one that is false or NULL ends the row, so a later one cannot fail for it. An `AND` deeper inside an expression goes on after NULL, as in PostgreSQL.
* An expression whose value nobody needs is not computed, unless it is volatile. So Tenax may succeed where PostgreSQL fails.
* **A column of a subquery that nobody reads is not computed,** unless the subquery needs it itself, or it is volatile or returns rows. `EXISTS` computes none of its targets, volatile ones included, as in PostgreSQL. A constant of a simple subquery or a one-row `VALUES` takes its column's place where the query around it uses it, unless an outer join can make it NULL.
* **What PostgreSQL computes on its own stays whole.** A `WITH` query that is `MATERIALIZED`, read more than once without `NOT MATERIALIZED`, recursive or volatile computes every column and gives no constant. A subquery with its own `WITH` gives no constant. `UNION ALL` leaves columns out of its members only if their types are the same, and a member that PostgreSQL merges into the query still has its constants computed.
* **Constants follow PostgreSQL,** which computes them while planning. `CASE WHEN x > 0 THEN x ELSE 1/0 END` fails even if `x` is always positive, but `CASE WHEN 1=0 THEN 1/0 ELSE 1 END` does not, because that branch can never be reached.
* **The query of an `INSERT` is merged with the casts to the columns,** as PostgreSQL does it, unless it has a limit, an order or a volatile target. So a constant that does not fit fails even if the query gives no rows, and constants fail in the order of the table's columns. Several rows of `VALUES` are computed in the written order.
* **A long parameter is stored once per statement,** however often the statement uses it. Parameters of more than a few bytes stay parameters in the plan, and the executor compares them where they lie. Otherwise one parameter of 1 MB that is used 6,400 times fills the memory of the server. For key ranges and the order of a scan they count as constants.
* **Only memory that is held at the same time counts against the limit of a statement.** What a function needs for one row is free again for the next, so a filter may read any number of rows. Constants computed for the plan, values that wait inside an expression or an unfinished row, and the rows of a sort each have to fit into `tenax.result_buffer`. One long value may be used even if it alone is larger.
* **The keys that an index scan sorts for an `UPDATE` count in the memory of the statement.** Each row that is written costs the transaction more bytes than its key costs in memory. So with the default `tenax.result_buffer`, which is larger than the [limit of a transaction](transactions.md#limits-and-copy), the keys never stop an `UPDATE` that writes every row it finds and fits into a transaction. But all keys are gathered before the first row is written, so an `UPDATE` that is far too large for a transaction can end with `53200` instead of `54000`. And rows that the index finds and another condition then drops fill the memory with keys and cost the transaction no write, so such an `UPDATE` can end with `53200` even if it writes little.
* **`UPDATE ... FROM` that changes a unique key sorts its joined rows,** unless the join keeps the order of the table. It sorts only the columns that the write needs, but these rows count in full. A small value takes more bytes in memory than in the transaction. So with many small columns it can end with `53200` although the changes would fit into a transaction.

# Milestone 3.1: Tables, Rows & Queries on One Table

[Back to Milestone 3](milestone-3.md)

The thinnest complete path through all packages: a statement is bound, planned, run and committed. It has few types and no transactions of several statements, but nothing in it is thrown away later.

**Everything after it waits for this part,** so it stays small and is cut for work side by side:

1. First only the data that passes between the packages: the bound statement, the plan, a batch of rows, and how a function is found by its OID.
2. Then at the same time: the binder, the planner and executor (tested with plans written by hand), schema changes, and the connection to the server.
3. Each statement and each operator gets a file of its own, because [later lanes](README.md#what-can-run-at-the-same-time) add theirs at the same time.

**Before the types of step 1 are fixed, measure how long Blood checks them.** [blood_sql](https://github.com/pauldix/blood_sql), an analytical SQL engine in Blood 0.0.21, found that [types which contain each other in a circle](https://github.com/pauldix/blood_sql/blob/adf9c34/docs/blood-notes.md#slow-type-checking-values-from-recursive-type-cycles) made `blood check` take minutes: a statement holds queries, and a query holds expressions that hold queries. Its way out is a number that points into a list instead of the value itself. Try it on our version with small examples, and let the result shape the bound statement and the plan. For the batch of rows, look at its [fast loops](https://github.com/pauldix/blood_sql/blob/adf9c34/docs/blood-notes.md#speed): filling a list of known size was about six times as fast as adding values one by one.

* **Binder (`tenax-binder`):** names of schemas, tables and columns, `search_path`, and the choice of operators, functions and casts by the rows of PostgreSQL's catalog. It records [every object and name a statement used](../catalog.md#which-transactions-a-schema-change-aborts), also names that were not found.
* **Planner and executor:** point lookups by primary key, ranges of the primary key, and full scans, as a closed enum of pull-based operators over `std.mem.Arena` ([execution.md](../execution.md)). A `WHERE` on the first key columns becomes a range, and `ORDER BY` on the key needs no sort.
* **The [read queue](../execution.md#the-read-queue)** for all reads of a statement ([ADR-0057](../decisions/0057-one-read-queue-per-statement.md)).
* **Memory** is reserved from the server's [budget](../foundationdb.md#overload), also by sorts. The budget covers the parser too, whose memory [has no limit](../server.md#limits) before.
* **Types:** `bool`, `int2`, `int4`, `int8`, `text`, `varchar`, `char(n)`, `name` and `oid`. Any other type is a clear `0A000`.
* **Schema:** `CREATE` and `DROP` of `TABLE`, `SCHEMA` and `DATABASE`, with `PRIMARY KEY`, `NOT NULL` and `DEFAULT`. `DROP` and `TRUNCATE` also remove the rows, by clearing their range.
* **Data:** `INSERT` (`VALUES` and `SELECT`), `UPDATE`, `DELETE`, `SELECT` with `WHERE`, `ORDER BY`, `LIMIT` and `OFFSET`, `RETURNING`, and `VALUES` as a query.
* **One statement, one transaction.** It is repeated by itself after a conflict when the [rules](../transactions.md#automatic-retry) allow it. Until [3.2](milestone-3.2.md), a statement on a table inside `BEGIN`, or together with others before one `Sync`, is `0A000`. It must never be committed on its own while the client believes in a transaction.

## Exit criteria

* [ ] Through `psql` and the five drivers, a table is created, filled, changed, read and dropped, in text and binary form. After a restart of the server, and through a second server, the same rows come back.
* [ ] After `DROP TABLE`, `TRUNCATE` and `DROP DATABASE`, FoundationDB holds no key of the rows any more.
* [ ] A statement that reads many rows waits in one task only, `LIMIT 1` starts only a few reads, and answers in any order give the same result ([ADR-0057](../decisions/0057-one-read-queue-per-statement.md)).
* [ ] Generated statements on one table give the same rows, command tag, error and SQLSTATE as PostgreSQL 18, for the types of this part.
* [ ] A statement that needs more memory than its budget fails with `53200`, also while it is parsed, and other clients notice nothing. In the simulation, [the Nth reservation is refused](../testing.md#simulation-generated-input-and-model-checking), and nothing is left over.
* [ ] A statement on a table inside `BEGIN` is refused and writes nothing.

# Milestone 12.1: Functions, `PL/pgSQL` & Cursors

[Back to Milestone 12](milestone-12.md)

* **SQL-language functions** (`CREATE FUNCTION`/`PROCEDURE`, `CALL`), also those that return sets and those with polymorphic arguments. The functions that `test_setup` could only [store](milestone-3.4.md) can be called now.
* **Functions and types of users in the catalog cache,** each with a key of its own like a table. This ends the [wide conflict](../catalog.md#which-transactions-a-schema-change-aborts) of a lookup by name.
* **`PL/pgSQL`** parser/compiler/interpreter: variables, control flow, cursors, `RECORD` types, `RETURN NEXT`/`RETURN QUERY`, `DO` blocks, and `EXCEPTION` blocks mapped onto savepoints. A block may catch `40001`, but its transaction [never commits](../decisions/0071-a-lost-snapshot-stays-lost.md).
* **What a function sees:** a `STABLE` one uses the command number of its caller, a query in a `VOLATILE` one takes [a new one](../transactions.md#writes-and-savepoints).
* **Transactions inside of procedures** (`COMMIT` in a procedure or `DO` block), where nothing before the `COMMIT` may be repeated by the automatic retry.
* **Cursors in SQL:** `DECLARE`, `FETCH`, `MOVE`, `CLOSE` and `WHERE CURRENT OF`, also `WITH HOLD`.
* **Limits:** a function that never ends can be cancelled, and endless recursion fails with PostgreSQL's error and not with the end of the server.
* **Tests to adopt:** YugabyteDB's `ddl_txn_isolation`, from "More involved save point test case" to the end, when `PL/pgSQL` is built.

## Exit criteria

* [ ] In the Tier B test files about functions, `PL/pgSQL` and cursors, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] Multi-node Blood DST passes for `PL/pgSQL` `EXCEPTION` blocks under conflicts and `commit_unknown_result`.
* [ ] Generated functions with loops, savepoints and errors give the same rows and errors as PostgreSQL 18.
* [ ] A function that loops for ever ends soon after a cancel request, and one that calls itself for ever fails with `54001`. Other clients notice nothing.

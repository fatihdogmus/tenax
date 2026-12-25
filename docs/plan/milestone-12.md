# Milestone 12: Procedural SQL, Triggers, Analytics & Partitioning

[Back to the plan](README.md)

* Implement **`PL/pgSQL`** parser/compiler/interpreter (variables, control flow, cursors, `EXCEPTION` blocks mapped onto savepoints, `RECORD` types, `RETURN NEXT`/`RETURN QUERY`) and SQL-language functions (`CREATE FUNCTION`/`PROCEDURE`).
* Implement **triggers** (`BEFORE`/`AFTER`, `ROW`/`STATEMENT`, `INSTEAD OF`, transition tables) executing atomically inside the statement's write buffer.
* Complete the **window functions** begun with `row_number()` in Milestone 5 (`OVER`, `PARTITION BY`, `ORDER BY`, frame clauses `ROWS`/`RANGE`/`GROUPS`, `FILTER`, `WITHIN GROUP` ordered-set aggregates, `GROUPING SETS`/`CUBE`/`ROLLUP`).
* Implement **declarative table partitioning** (`RANGE`, `LIST`, `HASH` partition routing, partition pruning, `ATTACH`/`DETACH PARTITION` via [online schema changes](../catalog.md#online-schema-changes)), updatable views, materialized views (`REFRESH MATERIALIZED VIEW`), generated columns (`STORED`), and `MERGE`.

## To decide with the owner

* Let `CREATE EXTENSION pgcrypto` succeed, for Umami, and refuse only the functions that are missing.
* Make `CREATE DATABASE ... TEMPLATE` fast: the tests of Synapse create 4,034 copies.

## Exit criteria

* [ ] Tier B test groups for `plpgsql`, triggers, window functions, partitioning, views, generated columns, and `MERGE` pass in order-aware mode.
* [ ] Multi-node Blood DST passes for `PL/pgSQL` `EXCEPTION` blocks under conflicts and `commit_unknown_result`, and for concurrent `ATTACH`/`DETACH PARTITION` under partitions. A block may catch `40001`, but its transaction [never commits](../decisions/0071-a-lost-snapshot-stays-lost.md).
* [ ] `std.Tape`-shrunk differential fuzzing extended to window functions, CTEs, triggers, and `JSONB`/array queries runs clean against the oracle.
* [ ] The tests of Umami and Synapse, and Temporal with its search database, give the same results as on PostgreSQL 18.

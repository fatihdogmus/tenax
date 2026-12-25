# Milestone 5: Relational Breadth & Metamorphic Planner PBT

[Back to the plan](README.md)

* Secondary and unique B-tree indexes (composite, expression, partial, `INCLUDE` covering columns), transactionally maintained in the same FDB transaction as row writes; planner index selection and index-only scans.
* `CHECK` and `FOREIGN KEY` constraints with referential actions (`CASCADE`, `SET NULL`, `SET DEFAULT`, `RESTRICT`), and foreign keys that are checked at `COMMIT` (`DEFERRABLE`, `SET CONSTRAINTS`, [deferrable foreign keys](../choices.md#deferrable-foreign-keys-in-phase-1)).
* Joins (nested loop, index nested loop that looks up many rows at once through the [read queue](../execution.md#the-read-queue), hash join, merge join), `GROUP BY`, aggregates, `HAVING`, `DISTINCT`, set operations (`UNION`/`INTERSECT`/`EXCEPT`), scalar and correlated subqueries, CTEs (`WITH` and `WITH RECURSIVE`), `INSERT ... ON CONFLICT`.
* Epoch-fenced sequences ([ADR-0022](../decisions/0022-sequence-blocks.md)), `SERIAL`/`IDENTITY` columns, simple views, `PREPARE`/`EXECUTE`, planned again when [an object they use has changed](../catalog.md#the-catalog-and-its-cache).
* `psql` meta-commands (`\d`, `\dt`, `\di`, `\d <table>`) and the `pg_catalog` helper functions they depend on (`pg_get_expr`, `format_type`, `pg_get_indexdef`, etc.).

## What real applications need

* **A small part of arrays, and `row_number()`,** because Keycloak, Gitea, the JDBC driver and `\d <table>` need them ([audit](../audit/application-sql.md#1-a-small-part-of-arrays)):
  * array values of the Phase 1 types as constants, parameters and results, in text and binary form;
  * `= ANY (array)` and `<> ALL (array)`, with an index used for `= ANY`;
  * reading one element with a subscript, `ARRAY(SELECT ...)`, `array_to_string`, `array_upper`, `current_schemas` and `information_schema._pg_expandarray`;
  * `row_number()` with `PARTITION BY` and `ORDER BY`.

  Array columns in users' tables, slices, changing single elements and everything else about arrays and window functions stay in Phase 3.
* **More that real applications need** ([seven more applications](../choices.md#seven-more-applications), [stored JSON](../choices.md#stored-json-in-phase-1)): `json` and `jsonb` columns that are stored and read back, without operators and functions; `COMMENT`; `DISCARD ALL`; `array_agg`, `array_position` and `generate_subscripts`.

## Tests to build or adopt

* Adopt the [borrowed scenarios](../testing.md#borrowed-scenarios) that need indexes and constraints: CockroachDB's eight files, and YugabyteDB's `ddl_txn_indices`, `ddl_txn_isolation` and `ddl_txn_fk`.
* Adopt three of YugabyteDB's isolation specs, in which two sessions try to break a rule together: `fk-relationship`, `check-constraint-locking` and `fk_triggers_use_latest_snapshot`. In the last one, 16 of 37 permutations defer constraints.
* Adapt the remaining isolation specs of [group 2](../audit/isolation-specs.md#group-2-judged-by-serial-orders) for which Phase 1 is enough, and propose a rule to the owner for the four of [group 3](../audit/isolation-specs.md#group-3-table-changes).
* The data checker that runs after every test, and the replay of statements recorded from real applications ([climbing with agents](../testing.md#climbing-with-agents)). Record them between the application and PostgreSQL, as messages in the format of the wire scripts, because a server log has no parameters and no results. Which recordings may be committed is in [recordings count as code](../choices.md#recordings-count-as-code).

## To decide with the owner

* Measure how many conflicts changed nothing that the statement used, to see whether such transactions are worth saving.
* Choose between joins with FoundationDB's estimate of a range's size.
* Turn outer joins into inner joins only with a small table of proven rules.

## Exit criteria

* [ ] In the core files about joins, aggregates, subqueries, set operations, constraints, B-tree indexes and sequences, every core statement passes in order-aware mode, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [ ] The JDBC driver's metadata calls (`getTables`, `getColumns`, `getPrimaryKeys`, `getIndexInfo`) and `\d <table>` return the same as on PostgreSQL 18.
* [ ] **Metamorphic planner PBT** passes: `SeqScan(Q) ≡ IndexScan(Q) ≡ IndexOnlyScan(Q)` plus SQLancer-style **TLP** (Ternary Logic Partitioning) and **NoREC** properties across `std.Tape`-generated schemas and queries. The generated data holds values that are equal but look different, and results are compared as text.
* [ ] For a fixed list of query shapes, a test states how many keys Tenax may read: equality on the first columns, equality and one range, `IN` and `= ANY`, `OR` over two indexes, `ORDER BY ... LIMIT` forwards and backwards, `(a, b) < ($1, $2)`, `LIKE 'abc%'`, `lower(x) = $1`, `IS NULL`, a partial index, and a filter that may be switched off with `NULL`. Whichever plan is chosen, a change that would alter the answer causes a conflict.
* [ ] Generated statements that insert, move and delete several related rows at once give the same rows and the same first error as PostgreSQL 18. They include the same key twice, `ON CONFLICT`, several changes in one `WITH`, and cascades that meet in one row.
* [ ] Generated SQL of several sessions, with unique and foreign keys, cascades, `ON CONFLICT` and savepoints, agrees with its replay on PostgreSQL. The check fails when an index entry, a cascade or a conflict range is left out on purpose.
* [ ] Multi-node Blood DST + `pkg/verify` pass for concurrent `nextval`/`setval`/`ALTER SEQUENCE`, unique-index contention, and prepared-statement invalidation under concurrent DDL.
* [ ] Multi-node Blood DST passes for constraints: sessions add, move and delete parents and children, and update different columns of one `CHECK` rule, under faults. No child is ever left without its parent, no stored row breaks a `CHECK` or `NOT NULL` rule, and adding a child never fails because a parent's other columns changed. Deleting a parent never fails because children of other parents changed, also without an index on the foreign key.
* [ ] No plan fails where the [plain plan](../execution.md#expressions-that-can-fail) of the same query succeeds, for generated queries whose data holds values that cannot be converted. The [fixed cases](../testing.md#generated-sql) give PostgreSQL's answers. The check fails when a condition that can fail is moved below a join.
* [ ] Creating a table with a `SERIAL` or `IDENTITY` column and inserting into it works in one transaction. `nextval`, `setval`, `nextval` in one transaction gives what PostgreSQL gives, also after a rollback. Two databases never share cached sequence numbers.
* [ ] A prepared statement is planned again after `ALTER TABLE` and after `ROLLBACK TO SAVEPOINT` in the same transaction, and fails as in PostgreSQL when its columns changed.
* [ ] All borrowed scenarios pass in order-aware mode. The three isolation specs, and PostgreSQL's own of groups 1 and 2 for which Phase 1 is enough, pass under the rules of [ADR-0060](../decisions/0060-judge-tenax-by-commit-order.md).
* [ ] The data checker finds an index entry that was removed, added or changed on purpose, and finds nothing after every regression file, simulation and cluster test.
* [ ] The recorded statements of Gitea, Keycloak, Temporal, Redmine and Nextcloud replay against Tenax and PostgreSQL, and the scoreboard shows the rate for each application.
* [ ] Generated statements with deferred foreign keys, savepoints and `SET CONSTRAINTS` give the same rows and errors as PostgreSQL 18. The check fails when a check that was rolled back still runs, and when one that is due is forgotten.
* [ ] Generated JSON texts, valid and invalid, give the same output or error as PostgreSQL 18 for `json` and `jsonb`, in text and binary form. Everything that computes with them is `0A000`.
* [ ] `pgbench` initializes and runs its TPC-B-like workload against a 3-node Tenax cluster.
* [ ] sysbench OLTP and the TPC-C derived workload run unmodified at small sizes on the same cluster, and the TPC-C consistency checks pass.
* [ ] The [scan and write](../BENCHMARKS.md#3-workloads) workload is measured, and the owner has the share of scanning transactions that commit, next to PostgreSQL's.
* [ ] `std.Tape`-shrunk differential fuzzing extended to joins, aggregates, and subqueries runs clean against the oracle.

# Milestone 5.4: Sequences, Views & Prepared Statements

[Back to Milestone 5](milestone-5.md)

* **Epoch-fenced sequences** ([ADR-0022](../decisions/0022-sequence-blocks.md)): `CREATE`, `ALTER` and `DROP SEQUENCE`, `nextval`, `currval`, `lastval` and `setval`, from blocks that each server keeps ([rules](../transactions.md#sequences)). These functions take a sequence by every number that PostgreSQL accepts as its OID, also an `int2` or a negative one.
* **`SERIAL` and `IDENTITY` columns,** with the sequence that belongs to the column.
* **Simple views,** also `CREATE OR REPLACE`, temporary and recursive ones. A view depends on the objects it uses, so `DROP` refuses or cascades as in PostgreSQL ([ADR-0056](../decisions/0056-drop-reads-its-dependents.md)). Changing data through a view is Phase 3.
* **`PREPARE`, `EXECUTE` and `DEALLOCATE`,** planned again when [an object they use has changed](../catalog.md#the-catalog-and-its-cache). The same holds for statements that drivers prepare through the protocol.
* **Schema changes that meet other transactions:** the four specs of [group 3](../audit/isolation-specs.md#group-3-table-changes) that Phase 1 can run, `alter-table-1`, `alter-table-2`, `sequence-ddl` and `drop-index-concurrently-1`. PostgreSQL makes one side wait, and Tenax aborts the transactions that used the old object ([ADR-0024](../decisions/0024-schema-changes-abort-only-users.md)). So each run must fit some serial order of the commits, and a transaction that wrote and used an object which another committed schema change altered must have failed with `40001`.

## Exit criteria

* [x] In the core files about sequences, identity columns, views and prepared statements, every core statement passes in order-aware mode that needs only features built by now, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [x] Multi-node Blood DST + `pkg/verify` pass for concurrent `nextval`/`setval`/`ALTER SEQUENCE`, and for prepared-statement invalidation under concurrent DDL. No number is given out twice.
* [x] Creating a table with a `SERIAL` or `IDENTITY` column and inserting into it works in one transaction. `nextval`, `setval`, `nextval` in one transaction gives what PostgreSQL gives, also after a rollback. Two databases never share cached sequence numbers.
* [x] A prepared statement is planned again after `ALTER TABLE` and after `ROLLBACK TO SAVEPOINT` in the same transaction, and fails as in PostgreSQL when its columns changed.
* [x] The entry of `truncate` in `testkit/given_up.toml`, which waits for `SERIAL` columns, is gone.

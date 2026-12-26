# Milestone 3.4: `COPY`, Temporary Tables, `ALTER TABLE` & `test_setup`

[Back to Milestone 3](milestone-3.md)

What PostgreSQL's test suite needs before most of its files can say anything. `test_setup` makes the tables that all other files use.

* **`COPY FROM` and `TO`** (`STDIN`/`STDOUT` and server-side files) as specified in [transactions.md](../transactions.md#limits-and-copy): all-or-nothing by default, chunked only with `tenax.copy_chunked` or `CHUNKED true`.
* **Temporary tables,** which live [in the session](../catalog.md#the-catalog-and-its-cache) and hide a table of the same name, as `char` and `varchar` expect, and `CREATE TABLE AS`.
* **`ALTER TABLE`** as far as it fits into one transaction: add, drop and rename columns, defaults, `NOT NULL`, and a new type for a column. Adding a column [rewrites nothing](../decisions/0013-row-encoding.md). A change that is too large for one transaction fails with `54000` and changes nothing, until [Milestone 8](milestone-8.md).
* **`VACUUM` and `ANALYZE`** that do nothing.
* **What [`test_setup`](../audit/tier-a-dependencies.md#what-test_setup-needs) needs beyond Tier A,** in the smallest form that is honest: storing `point` and `path`, copying columns from parent tables, catalog entries for an enum and two ranges, stored SQL functions, operator classes, `GRANT` on a schema, and an empty tablespace. Reading a parent without `ONLY`, and calling a stored function, are errors until Phase 3, never wrong answers.
* **Helper functions in C** that `test_setup.sql` declares get native Blood versions, found by the name of their symbol.
* **Borrowed scenario:** YugabyteDB's `ddl_savepoint_toggle` as the first of the [borrowed scenarios](../testing.md#borrowed-scenarios).

## Exit criteria

* [ ] `test_setup.sql` runs cleanly against Tenax.
* [ ] The Tier A tests `varchar` and `char` pass in order-aware mode.
* [ ] In `text`, `insert` and `select`, every core statement passes that needs only features built by now, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [ ] `COPY` tests pass: a default `COPY` over 10 MB writes nothing and names both opt-ins; a chunked one loads fully; a chunked one that fails partway reports exactly the rows that were committed; chunked inside an explicit transaction is rejected.
* [ ] Generated histories that mix `ALTER TABLE` with writes, savepoints and rollbacks give the same rows as PostgreSQL 18, also for rows written before the change.
* [ ] The Tier A files that pass also pass with the smallest internal sizes, and with every autocommit statement forced to retry once. A test covers each rule of the [automatic retry](../transactions.md#automatic-retry). A write with `RETURNING` is repeated while its answer fits into the buffer, and never after a byte has been sent.
* [ ] Every wire script that `testkit/tenax_wire.toml` lists for Milestone 3 passes completely, and its entry is gone.
* [ ] The entry of `psql` in `testkit/given_up.toml`, which waits for `COPY`, is gone.
* [ ] The entry of `float8`, line 196, in the same file, which waits for temporary tables and `UPDATE`, is gone.

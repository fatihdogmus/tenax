# Milestone 5.5: What Real Applications Need

[Back to Milestone 5](milestone-5.md)

Drivers, ORMs and `psql` read the catalog with queries of their own before an application does anything. The [audit of Gitea and Keycloak](../audit/application-sql.md) and that of [twelve more applications](../audit/applications.md) say what they send.

* **A small part of arrays, and `row_number()`,** because Keycloak, Gitea, the JDBC driver and `\d <table>` need them ([audit](../audit/application-sql.md#1-a-small-part-of-arrays)):
  * array values of the Phase 1 types as constants, parameters and results, in text and binary form;
  * `= ANY (array)` and `<> ALL (array)`, with an index used for `= ANY`;
  * reading one element with a subscript, `ARRAY(SELECT ...)`, `array_to_string`, `array_upper`, `current_schemas` and `information_schema._pg_expandarray`;
  * `array_agg`, `array_position` and `generate_subscripts`, which every Rails application sends;
  * `row_number()` with `PARTITION BY` and `ORDER BY`.

  Array columns in users' tables, slices, changing single elements and everything else about arrays and window functions stay in Phase 3.
* **Stored JSON:** `json` and `jsonb` columns that are stored and read back, without operators and functions ([why](../choices.md#stored-json-in-phase-1)).
* **`COMMENT`, `DISCARD ALL` and `DEALLOCATE ALL`** ([seven more applications](../choices.md#seven-more-applications)).
* **`psql` meta-commands** (`\d`, `\dt`, `\di`, `\d <table>`) and the `pg_catalog` helper functions they depend on (`pg_get_expr`, `format_type`, `pg_get_indexdef`, etc.).
* **Expressions of indexes and `CHECK` constraints stored with the casts that PostgreSQL adds,** which `pg_get_indexdef` shows. Until then they are bound again as they were written: with an index on `(a + c)` over two `int` columns, changing `c` to `numeric` and then `a` to `text` fails with `42883`, where PostgreSQL keeps `a::numeric + c`.
* **The views of the catalog** that applications read: `information_schema.columns`, `information_schema.sequences`, `pg_indexes`, and [the functions seen in the logs](../audit/application-sql.md#other-things-to-know), such as `to_regproc` and `pg_get_keywords`.
* **Advisory locks that really lock** ([how](../transactions.md#advisory-locks)), with `LOCK TABLE` and `lock_timeout`. The model comes first. Redmine takes such a lock at its first start, so [Milestone 7.2](milestone-7.2.md) cannot begin without them.

## Exit criteria

* [ ] The JDBC driver's metadata calls (`getTables`, `getColumns`, `getPrimaryKeys`, `getIndexInfo`) and `\d <table>` return the same as on PostgreSQL 18.
* [ ] Generated arrays of all Phase 1 types give the same text, binary form, result or error as PostgreSQL 18. `= ANY` reads as few keys as `IN` does in [5.1](milestone-5.1.md).
* [ ] Generated JSON texts, valid and invalid, give the same output or error as PostgreSQL 18 for `json` and `jsonb`, in text and binary form. Everything that computes with them is `0A000`.
* [ ] A simulated cluster under faults never has two sessions that both hold the same advisory lock and both commit, and no lock outlives its session for good. A session that waits for a lock holds no thread.
* [ ] `rollback()` in psycopg, and `\d` and `\gdesc` in `psql`, pass in the [driver programs](../../testkit/README.md#real-drivers).

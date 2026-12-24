# The SQL that Gitea and Keycloak send

Milestone 7 runs both applications unmodified ([Gitea and Keycloak](../choices.md#gitea-and-keycloak)). This audit checks early whether Phase 1 has what they need. Twelve more applications were [recorded later](applications.md).

**Result: Gitea nearly fitted the original plan. Keycloak did not, for three reasons:**

| Problem | Who has it | Answer |
|---|---|---|
| [Arrays](#1-a-small-part-of-arrays) were planned for Phase 3 | Keycloak, Gitea, the JDBC driver, `psql` | Decided: a small part of arrays moves into Milestone 5 |
| [`SKIP LOCKED`](#2-skip-locked) is an error | Keycloak | Decided: it stays an error by default, and a setting allows it |
| [A transaction of 11 seconds](#3-the-first-start-of-keycloak) at the first start | Keycloak | Decided: install the tables with Keycloak's own SQL export |

## How it was done

Both applications ran against vanilla PostgreSQL 18.6 with `log_statement=all`, and were used through their
web pages and APIs. `testkit audit-log` then parsed every statement in the logs with PostgreSQL's parser and
sorted it by the rules in `testkit/features.toml`. The source code was read for what a short run does not reach.

| | Gitea 28.5.0 | Keycloak 26.8.2 |
|---|---|---|
| Image | `gitea/gitea@sha256:619803f3608fee9d3689e7747343f09ca341230a0c32122740802609b097fa3d` | `quay.io/keycloak/keycloak@sha256:8671e6d0c04be1cbad611282a4f01180c548af08a2b028686b00245e90c24406` |
| Source commit | `e8593fc0200c32cf9a6511de73fe87d93f8fceb2` | `e514445f9dcdabc5bdcf67cab56c1e49655de067` |
| Different statements | 1322 | 1972, and 1633 in a second run with `--features=stateless` |
| Refused by the parser | 0 | 0 |
| Need more than Tier A | 1 | 30, and 12 in the second run |

Statements of the audit itself, about `pg_stat_statements`, are not counted.

Not exercised:

- Gitea: mirrors, LFS, blocking users, Actions runners, review comments on lines of code, code search.
- Keycloak: permission tickets, evaluating policies, exchanging tokens, members of organisations. A restart was only
  tried by starting a second node on the same database.

## 1. A small part of arrays

27 of Keycloak's statements use arrays, and one of Gitea's.

- **21 are ordinary queries of Keycloak.** Its query library, Hibernate, loads rows for several keys at once with
  `where REALM_ID = any ($1)`, and sends the keys as one array. Loading a realm, a group or a user does this.
- **6 come from the JDBC driver and Liquibase**, which read the catalog at the start. They use `<> ALL ('{...}'::text[])`,
  subscripts such as `con.conkey[pos.n]`, `current_schemas(true)` and `information_schema._pg_expandarray`.
  Other Java applications that look up tables or columns send the same queries.
- **Gitea's ORM** reads the columns of each table with `f.attnum = ANY (p.conkey)`.
- **`psql` needs them too.** `\d TABLE`, promised in Milestone 5, sends `any (pol.polroles)`, `array(select ...)`,
  `array_to_string` and `array_upper`. This was logged in the same way.

One of the driver's queries also uses a window function: `row_number() OVER (PARTITION BY ... ORDER BY ...)`.
Every call of `DatabaseMetaData.getColumns` sends it.

**Decided** ([a small part of arrays](../choices.md#a-small-part-of-arrays)). These are in Milestone 5, and the rest of arrays and window functions stays in Phase 3:

- array values of the Phase 1 types as constants, parameters and results, in text and binary form;
- `= ANY (array)` and `<> ALL (array)`, with an index used for `= ANY`;
- reading one element with a subscript, `ARRAY(SELECT ...)`, `array_to_string`, `array_upper`, `current_schemas` and
  `_pg_expandarray`;
- `row_number()` with `PARTITION BY` and `ORDER BY`.

Array columns in users' tables, changing single elements, slices and the other array functions stay in Phase 3.
Dropping Keycloak from Milestone 7 instead would not have helped: JDBC metadata and `\d` would still fail.

## 2. SKIP LOCKED

`SELECT ... FOR UPDATE SKIP LOCKED` means "give me these rows, but leave out those another transaction has locked".
Tenax [answers it with an error](../transactions.md#row-locks), because it never waits for locks and job queues rely on this clause.

Keycloak uses it in normal work. In the log it was sent 27 times, for two purposes:

- to refresh a login session, 11 times for the user's session and 14 times for the client's
  (`JpaUserSessionPersisterProvider.java:348` and `:503`);
- to delete old events in the background, twice (`JpaEventStoreProvider.java:296`).

With an error in these places, updating a session would fail. Turning off Keycloak's persistent sessions may avoid the first
purpose, but not the second. This was not tried.

In Tenax no row is ever locked, so there is nothing to skip: returning all rows and treating the clause like
plain `FOR UPDATE` follows the rules of the statement. If two transactions take the same row, one of them gets
`40001` when it commits. What gets lost is efficiency, and safety for work outside the database: two workers may both
send the same e-mail before one of them fails. That is the case the error protects.

**Decided.** The error stays the default, and the setting `tenax.skip_locked = for_update` allows the clause
([ADR-0046](../decisions/0046-skip-locked-opt-in.md)). Keycloak can turn it on in its connection URL without being modified. Chunked `COPY`
already [works the same way](../transactions.md#limits-and-copy): safe by default, with an opt-in. `NOWAIT` stays an error; neither application sent it.

## 3. The first start of Keycloak

Keycloak protects the creation of its tables with a lock: one connection runs
`SELECT ID FROM databasechangeloglock WHERE ID=1 FOR UPDATE` and keeps that transaction open while another connection
creates the tables. **On vanilla PostgreSQL this took 10.9 seconds.** Tenax ends a transaction after about 5 seconds, so
the first start would fail. A second transaction of this kind took 3.1 seconds.

These were the only long ones:

| | Transactions | Over 1 s | Over 3 s | Over 5 s | Longest |
|---|---|---|---|---|---|
| Gitea | 259 | 0 | 0 | 0 | 0.3 s |
| Keycloak | 4198 | 12 | 2 | 1 | 10.9 s |

The numbers are from one user on an idle machine. Milestone 7 measures them properly.

**Decided** ([Keycloak's first start](../choices.md#the-first-start-of-keycloak)). Keycloak documents a mode for this: `--spi-connections-jpa--quarkus--migration-strategy=manual` writes the SQL
into a file, which `psql` then runs. Milestone 7 installs Keycloak that way, and the known limits say so. This is
not tested yet, and the 3.1-second transaction leaves little room on a slower system. If it is not
enough, the choice is between long transactions, which the plan has after v1.0, and another application.

## Other things to know

None of these needs a decision now.

- **Neither application retries after `40001`.** No code that looks for this error was found in either. Tenax retries single
  statements by itself, but a failed `BEGIN ... COMMIT` block reaches the user as an error. Milestone 7 measures how often.
- **Gitea runs Git commands inside open transactions**, for example when it deletes a branch
  (`services/repository/branch.go:631`). That is fast on a small repository, but on a large one it may pass 5 seconds.
- **`FOR UPDATE` is everywhere in Keycloak**, over 100 times in the log. [Row locks](../transactions.md#row-locks) cover it.
- **Also needed, seen in the logs:** `ON CONFLICT ... DO UPDATE ... RETURNING`, `DELETE ... USING`, partial indexes, savepoints,
  `SET LOCAL synchronous_commit`, `SERIAL`, `to_regproc`, `pg_get_keywords`, `pg_indexes` and `information_schema.columns`.
- **Also needed, found only in the source:** `CREATE INDEX CONCURRENTLY` and `DROP INDEX CONCURRENTLY` (they can work like the
  ordinary commands), `ALTER INDEX ... RENAME`, `ALTER SEQUENCE ... RENAME`, `setval`,
  `information_schema.sequences` and `SHOW wal_level`.

## Do it again

Start PostgreSQL with `log_destination=jsonlog`, `logging_collector=on` and `log_statement=all`, use the application,
and run `testkit/out/testkit audit-log FILE`.

The rules prefer a false alarm to a miss. One was found here: the driver's query for columns is also listed under
"transaction ID" types, because it says `SELECT *` over a subquery that reads `pg_class`.

# PostgreSQL compatibility

How Tenax gets PostgreSQL's syntax, catalog, collations and errors right. How compatibility is measured is in [testing.md](testing.md).

## The parser

Records: [ADR-0007](decisions/0007-postgresql-parser.md), [ADR-0002](decisions/0002-parser-linking.md)

Parse SQL via `tenax-parser-ffi` wrapping `libpg_query` (PostgreSQL 18), which is PostgreSQL's own parser as a C library. Accept the isolated C dependency to eliminate grammar drift, syntax-error mismatch, and parser maintenance.

Link it as an archive built by its own Makefile, and convert its JSON tree by hand: every node lists the fields it accepts, so an unsupported clause is an error and never dropped silently. Do not use Blood's generated Protobuf decoder until it stops overflowing the stack on ordinary queries.

The client's text is read with its session's `standard_conforming_strings`, `escape_string_warning` and `backslash_quote`, as they are when the message arrives. Stored texts are always read with the defaults. A view stores a piece of the client's text, so under `standard_conforming_strings = off` each of its plain strings with a backslash is stored as `E'...'` (`nchar E'...'` for `n'...'`) and means the same under the defaults.

The conversion limits how deeply expressions nest, because a query that uses up the stack of its thread would end the server. Too deep is PostgreSQL's error `54001`. A construct that needs more stack counts as several levels. The depth goes on through the texts of views and of `WITH` queries. A reference to one counts as if its text stood there, and several references count as the deepest one. So one limit holds for a statement with all of them. `CREATE VIEW` refuses a query that could not be read through the view. In a function that calls itself, every `?` reserves room on the stack for a whole result, and so does everything that the compiler inlines. So the functions that walk an expression handle only frequent constructs themselves and leave the others to functions marked `@inline(never)`. When you add a construct that nests, add it to the tests that nest every construct up to the limit, in `pkg/parser` and `pkg/server/statements`.

The planner counts the steps that a statement's plan stacks on each other: joins, levels of `UNION`, conditions with `EXISTS` or `IN (SELECT ...)`, and calls that wait for each other. The count is in one place, `STEP_LIMIT` in `pkg/builtins/context.blood`. Parts side by side count as the largest one. Above the limit the answer is `54001`, while PostgreSQL goes on. A statement with all its views can have at most about 120 joins, conditions with `EXISTS` or `IN (SELECT ...)`, or `UNION ALL` branches that stack on each other, and about 70 queries nested in each other. PostgreSQL answers larger ones. The limit leaves room below what the weakest step reaches on a session's stack. That weakest step is a `UNION` written in brackets, one inside the other, so whoever changes a planner step has to look at that form first. Whoever adds a planner step that stacks on another counts it there and adds it to the tests in `listed_steps_tests.blood`.

PostgreSQL compares the left side of `BETWEEN`, and of `IN` with columns in its list, once per bound or item, and so do we. Nested, a short statement would grow until the server has no memory left. So each statement has one allowance for all its copies, in `pkg/binder/expressions/copies.blood`, and beyond it the answer is `54001`. Whoever copies an operand charges the allowance before making the copy.

## Types, functions and operators

Record: [ADR-0008](decisions/0008-postgresql-catalog-data.md)

PostgreSQL's own files describe its types, functions, operators, casts, aggregates and operator classes. They bootstrap `pg_catalog` and drive `tenax-binder`. They are vendored in `third_party/postgres-catalog/`, and `testkit catalog-data` turns them into the rows of `tenax-catalog` in `pkg/catalog/data/boot_rows.blood`, as `genbki.pl` turns them into PostgreSQL's bootstrap data. `testkit catalog` compares those rows with PostgreSQL. What `initdb` adds or changes after its bootstrap is not in them, and each such difference is listed in `testkit/tables/catalog_differences.blood`.

Abbreviations of time zones, such as `CET`, are those of PostgreSQL's set `Default`. `testkit zone-abbreviations` generates them from the oracle into `pkg/types/zone/zone_abbreviations.blood`. The zones themselves come from the [machine of the server](server.md#time-zones).

The types `regclass`, `regnamespace` and their relatives store the OID of an object and show its name. A name is looked up in the [catalog of the transaction](catalog.md#the-catalog-and-its-cache) and with the `search_path` at the moment when it is read or shown, so a row that waits in a cursor shows the name its object has at the `FETCH`. A `DEFAULT` or a `CHECK` keeps the OID, so it survives a rename, and `DROP` treats it as a dependent of the object. As in PostgreSQL, the detail of a duplicate key shows the number, and every other message the name.

Register Blood built-in implementations by PostgreSQL OID. Calling an unimplemented OID must raise a clear `FEATURE_NOT_SUPPORTED` (`0A000`) error naming the OID, never a silent wrong result.

## Versions

Records: [ADR-0075](decisions/0075-postgresql-18-6.md), [ADR-0009](decisions/0009-foundationdb-8.md), [exact pins](choices.md#exact-pins)

One pair of versions is used everywhere:

* **PostgreSQL 18.6**, the version whose grammar `libpg_query` 18.1.0 carries, across catalog `.dat` files, regression suite, `psql` client, oracle container, and reported `server_version`. Move to a newer 18.x only together with `libpg_query`. Stay on 18 through v1.0; PostgreSQL 19 is released, but `libpg_query` has no release for it yet.
* **FoundationDB 8.0.1+ (API version 800)** across `tenax-fdb-ffi`, `tenax-fdb-wire`, Docker Compose clusters, and Phase 2 `fdbserver` simulation. Apple marks 8.0.0 and 8.0.1 as pre-releases (the newest release not marked so is 7.4.8), so take 8.0.x patch releases as they appear, and require an 8.0.x that is no longer a pre-release for v1.0 certification.

The exact pins are in [VERSIONS.md](VERSIONS.md).

## Collations

Record: [ADR-0028](decisions/0028-collations.md)

Phase 1 supports `C`/`POSIX` byte-order collation only. Phase 3 adds full ICU collation support by encoding ICU collation sort keys into the [order-preserving key codec](storage.md#key-and-row-encoding) for indexed text columns and using ICU comparison in sort/comparison operators.

## Errors

Record: [ADR-0029](decisions/0029-exact-errors.md)

Centralize all error constructors in `tenax-types`/`tenax-wire`, copying exact message templates, `DETAIL`, `HINT`, cursor positions, and 5-character SQLSTATE codes from the pinned PostgreSQL 18 source.

`libpg_query` returns only the message and cursor position of a parse error; it drops the SQLSTATE, `DETAIL`, `HINT` and notices. The C code of `tenax-parser-ffi` calls the parser's internals and keeps all but the notices.

## The connection

`Connection` in `tenax-server` joins the login, the session, the settings and the answers. It has no socket, clock or random numbers: whoever holds the socket gives it bytes and does what `next()` says.

* **The loop.** Call `next()` until it returns `Receive`, `Pause` or `Close`. `Send` and `Cancel` are done at once and followed by another `next()`. Call `push` only after `Receive`, or memory is no longer bounded.
* **`Pause`** means that a statement sleeps. Call `resume()` when the time is over. `next()` repeats the same `Pause` until then, so keep the moment at which it ends.
* **The time.** Call `tell_time(now)` before each `next()` and `run()`, again at `work_deadline()` while the statement waits or sleeps, and at `silence_deadline()` while the client is silent. Call `begin_silence(now)` when the client has taken everything and has to send something. Without them, the [time limits](server.md#time-limits-of-a-session) do nothing.
* **At any time** a cancel, a shutdown, the end of `authentication_timeout` or a lost client may come: `cancel()`, `shut_down()`, `pass_deadline()`, `lose_client()`.
* **The secret for cancel requests** is 32 random bytes. A client of protocol 3.0 is told only the first four, so after the login give `told_secret()` to `ServerSessions.replace_secret`.
* **Users and databases** come from the service `Directory`. None of the calls above computes a password hash. Only `Verifier.new` is slow, and it is needed only when a password is set.
* **`LoginSeed`** needs 18 fresh random bytes for each connection, and one `salt_secret` that stays the same for the whole cluster. Its `iterations` must be those of the real verifiers, and their salts must have 16 bytes. Otherwise a client can tell which users exist.

## The login

* An unknown user, a user without a password and a wrong password look the same at every step: the unknown user gets a made-up salt that never changes.
* `Login.handle` accepts the answer to a look-up also after the login has ended, because the client may have gone meanwhile.
* A passed deadline closes the connection without a message, as in PostgreSQL.
* A new password goes through SASLprep (`wire.saslprep`) before it is hashed, so that different spellings of the same text are one password. A password that SASLprep refuses is hashed as it is. PostgreSQL looks for forbidden characters before it normalizes the text, although the standard says after, and Tenax does the same.

## Settings

* `pkg/settings/table.blood` holds the settings of PostgreSQL 18.6. `testkit settings-table` generates it from the oracle, so never edit it by hand. A setting of Tenax itself goes into the query of that command, in `testkit/tables/settings_table.blood`.
* A setting that means nothing to Tenax is checked and kept like any other, and has no effect.
* Storage parameters of tables and indexes are checked as PostgreSQL checks them, kept in `pg_class.reloptions`, and have no effect.
* `UPDATE pg_settings` changes a setting in PostgreSQL through a rule; Tenax refuses it with `0A000`.
* The timeouts work as [in PostgreSQL](server.md#time-limits-of-a-session). `lock_timeout` limits only the wait for an [advisory lock](transactions.md#advisory-locks), because nothing else waits for a lock.
* Isolation levels are shown as the client asked for them, although every transaction is [strictly serializable](transactions.md).

## The session

Records: [ADR-0070](decisions/0070-the-session-is-a-plain-function.md), [ADR-0065](decisions/0065-nothing-sent-means-no-byte-left.md), [ADR-0064](decisions/0064-a-cancel-finds-its-server.md), [PostgreSQL's bugs](choices.md#postgresqls-bugs)

`Session.handle` in `tenax-wire` takes one event and returns the actions that follow from it. The server around it obeys these rules:

* **Order.** Do the actions in the order given. Give the session a message only while `wants_message()` is true, and the result of `Start` before the next message. A cancel, a shutdown and a lost connection may come at any time.
* **Failures.** Work that fails while it runs, after its plan was finished, is reported as `FailedAfterPlanning`. PostgreSQL then leaves a dead portal behind, and the client can see it. A `Describe` of a statement that can no longer be planned is reported as `FailedAfterParameters`, because PostgreSQL sends the parameters before it plans again.
* **Repeating.** Keep a copy of the session from the start of each answer, and the messages since then. After a conflict, if `Outbox.may_repeat()`, put the copy back, call `restart()` and give the messages again. `Settle` says that this answer can no longer be repeated, for example because a part of it has been committed. `Work.Parse` must not touch the storage, because it runs before `Settle`.
* **The end.** On `Close`, send only what `Outbox.ready()` returns. PostgreSQL also drops replies that nothing has flushed when `Terminate` arrives.

Where Tenax differs from PostgreSQL 18.6 on purpose:

* **`Sync` always commits.** After `Execute` and then `Query` or `FunctionCall` without a `Sync` between them, PostgreSQL answers `Sync` with `ReadyForQuery` "I" but does not commit. The next command fails with `XX000 StartTransactionCommand: unexpected state STARTED`, and a write that was reported as done is lost. Its [manual](https://www.postgresql.org/docs/18/protocol-flow.html#PROTOCOL-FLOW-EXT-QUERY) says that `Sync` closes the transaction, "meaning to commit if no error". Tenax does that. This is [bug #19941](https://www.postgresql.org/message-id/flat/19941-cb6bf76c6239186f%40postgresql.org) of PostgreSQL 18 and 19, reported by others. On 22 December 2026 its developers planned to go back to what version 17 does, where the `Query` itself commits. When we move to a version with that fix, record the wire scripts again and follow it.
* **A `Bind` that is broken and also names a missing statement** gets the error about its layout. PostgreSQL looks for the statement first.
* **A start-up message with a broken layout and a wrong value for `replication`** gets the error about its layout. PostgreSQL looks at the value first.
* **Replication connections** are refused with `0A000`.
* **`GSSENCRequest`** is always answered with `N`.
* **`version()`** returns `PostgreSQL 18.6 (Tenax)`.
* **A client that closes its sending side** counts as gone. PostgreSQL first answers what it has already read.
* **No connections are kept for superusers** (`superuser_reserved_connections`).
* **A result of `repeat`** may be as large as `tenax.result_buffer`. PostgreSQL allows 1 GB. The error is `53200 out of memory` with a `DETAIL`.
* **The number that `bttextcmp`, `btnamecmp`, `bpcharcmp`, `byteacmp` and `uuid_cmp` return** has PostgreSQL's sign, but may have another size. PostgreSQL returns what `memcmp` of the C library gives, which differs between calls with the same arguments. Tenax returns the difference of the first bytes that differ.
* **`cbrt`, `exp`, `ln`, `log10` and `power` on `float8`** may differ in the last digit, so `cbrt(0.5)` ends in `7` and not in `8`. PostgreSQL calls the C library here, and Tenax the functions of Blood. `numeric` is exact. The comparison with PostgreSQL rounds these functions. Whether this stays is decided in [Milestone 6](plan/milestone-6.md#to-decide-with-the-owner).
* **A syntax error in the name of a type,** such as `'int4 int4'::text::regtype`, has no position when it is found while the statement runs. PostgreSQL then gives the position inside the name, as if it were one in the statement.
* **A message** may have at most 64 MiB, and 1 GB in PostgreSQL ([server.md](server.md#limits)).
* **`DISCARD PLANS`** checks its context and does nothing else because Tenax keeps no cached plans, so a kept statement with a literal whose reading depends on a setting, or like `'now'`, keeps its bound value.
* **A JSON text** may nest at most 15,000 arrays and objects, and fails with PostgreSQL's `54001` beyond that. PostgreSQL's limit follows from `max_stack_depth`, and is slightly lower with its default.
* **Temporary schemas** are not in `pg_namespace`, so `pg_is_other_temp_schema` is false for every schema.
* **Built-in descriptions** are missing: `pg_description` has no rows for PostgreSQL's own objects, so `obj_description('pg_class'::regclass)` is NULL.
* **The built-in views** show every object, whatever the user may do with it, until privileges exist. The columns of the views of `information_schema` have base types instead of the domains of `information_schema`, until domains exist ([Milestone 11.1](plan/milestone-11.1.md)). A database has the built-in views of the version that created it: later ones are missing there.
* **`pg_extension`** has no row for `plpgsql`, until PL/pgSQL exists ([Milestone 12.1](plan/milestone-12.1.md)).
* **Built-in views and the schema `information_schema`** cannot be dropped. PostgreSQL allows it to superusers.

Not supported yet, and refused with `0A000`:

* Tables of users for a role that is no superuser. Such a role can create at most temporary objects (otherwise `42501`), so an application has to log in as a superuser until privileges exist ([Milestone 13.1](plan/milestone-13.1.md)). `GRANT` and `REVOKE` on a schema are checked and kept but change nothing for anybody, and on other objects they are refused.
* `SET ROLE` and `SET SESSION AUTHORIZATION` to another user, also in the start-up message.
* Client encodings other than `UTF8` and `SQL_ASCII`.
* `pg_sleep` in a `VALUES` with more than one row.
* In a `SELECT` from a table: system columns, whole rows, and columns of the types `aclitem[]`, `pg_node_tree` and `anyarray`, but the select list of an `EXISTS` may name such a column if the query has no `DISTINCT`, `GROUP BY` or set operation.
* The row type of a table, or its array, as `regtype`.
* A user-defined function or type as a value, such as `'mood'::regtype`, in a `DEFAULT` or a `CHECK`.
* Calls of user-defined functions, except of a function in C whose symbol and types belong to one that Tenax has itself. Even such a function cannot be called in a `DEFAULT`, a `CHECK` or `ALTER COLUMN ... TYPE ... USING`.
* A name as `regclass` or another `reg*` type in a `FunctionCall` message.
* `FunctionCall` messages for volatile functions and for functions that Tenax does not have.
* Operators and functions on `json` and `jsonb`, and comparing, sorting, grouping or keys on `jsonb` (for `json`, PostgreSQL has no equality or ordering either, and Tenax gives its errors).
* Comparing, sorting and grouping arrays of `jsonb`.
* Arrays as table columns and as keys of indexes.
* `information_schema._pg_expandarray` works only in `FROM`, in direct `.x`/`.n` field selection, or as a subquery column whose `.x`/`.n` fields the outer query selects; everything else is refused.
* `current_schema` and `current_schemas` when `pg_temp` is the first schema of `search_path` that exists or could be made, and the session has no temporary object yet (PostgreSQL makes the temporary schema then).

Missing without an error: the `NOTICE` for an identifier in a statement that is cut to 63 bytes.

## Sources

* `libpg_query` (PostgreSQL 18 Parser): https://github.com/pganalyze/libpg_query

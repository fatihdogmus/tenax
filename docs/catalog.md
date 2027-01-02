# Catalog and DDL

How schema information is stored, cached and changed while other transactions run. This covers `tenax-catalog`.

Related: [postgres-compatibility.md](postgres-compatibility.md#types-functions-and-operators) for where the catalog data comes from, [storage.md](storage.md#key-layout) for the schema and name keys.

**In short:** the *catalog* is the database's description of itself: its tables, columns, types and functions. It is stored in FoundationDB like any other data, and every SQL node keeps a copy in memory. Two questions are answered separately: `\xff/metadataVersion` tells a node *whether its cache is fresh*, and per-object schema keys decide *which transactions a DDL aborts*.

## The catalog and its cache

Records: [ADR-0023](decisions/0023-catalog-in-foundationdb.md), [ADR-0054](decisions/0054-transaction-keeps-its-catalog.md), [ADR-0055](decisions/0055-reload-only-changed-objects.md), [ADR-0061](decisions/0061-renew-the-snapshot.md)

All catalog tables are stored in FDB.

* **Queries by name or by an index's table read the index entries** of `pg_class`, `pg_index` and `pg_namespace` instead of the whole table. Every writer of rows in these three tables goes through the functions that keep their entries in step: a new row sets its entries, a replaced row writes only the entries whose keys changed, and removing rows clears theirs. A new database writes the entries of its shipped rows too.

* Every SQL transaction **snapshot-reads `\xff/metadataVersion`** at startup (no conflict range), that is, when it [takes its read version](transactions.md#isolation-and-the-view-of-the-data). FDB returns it with the read version, so this adds no storage read, and it proves whether the cached catalog is current at that read version.
* **A transaction uses the catalog of its current read version,** also when a newer one has been loaded for others. It changes only when the transaction [renews its snapshot](transactions.md#renewing-the-snapshot): then `metadataVersion` is read again at the new version. Objects that the transaction has already used are the same there, because their schema and name keys were checked. A statement that is running keeps its plan. Otherwise it could read through an index that is still empty in its own view of the data, and lose rows. Cached objects are unchangeable versions, shared by all catalogs that contain them.
* Maintain a **transaction-local catalog overlay** layered over the node's cached snapshot so uncommitted DDL (`BEGIN; CREATE TABLE t...; INSERT INTO t...; ROLLBACK;`) is visible only inside its own transaction and disappears cleanly on rollback or savepoint abort.
* Temporary objects live in the session's own overlay and never bump `\xff/metadataVersion`. `pg_class` and the other catalog tables do not show temporary tables yet.
* Cached prepared statements and query plans record the version of every object and name they were bound to, and the `search_path`. They are used only if all of these are the same in the catalog of the transaction. Otherwise they are bound again.
  * They also re-bind when the transaction's own catalog overlay changes, through DDL or `ROLLBACK TO SAVEPOINT`. Uncommitted DDL does not move `metadataVersion`.
  * If a prepared statement would now return other columns, it fails with `0A000`, "cached plan must not change result type", as in PostgreSQL. The error also carries the routine name `RevalidateCachedQuery`, on this error only. pgJDBC and Rails prepare the statement again only if they see it.
  * **A portal belongs to the tables of its `Bind`,** also when other tables have their names by the time it runs. `Bind` does not check a statement against the catalog unless the transaction has changed the schema itself. So before the first such change, every open portal looks its tables up by name once more, with the `search_path` of its `Bind`. From then on it finds them by OID. If one is gone, it fails with `42P01`, "relation with OID ... does not exist".
* **Reloading.** When `metadataVersion` has moved, the server reads the range of [schema keys](storage.md#key-layout), `(db, "v", "o")`, at the transaction's read version, and loads only the objects whose versionstamp differs from the cached one. If the rows of such an object are gone, it was dropped and leaves the cache.
  * An object without a schema key is as it was when the database was created. The key of a dropped object stays, so that its next reader sees the drop.
  * It works in both directions: an older transaction gets the older catalog back, also if the server has already forgotten it.
  * The range is read as a snapshot, without a conflict range. Otherwise every schema change would abort every transaction that had to reload.
  * One reload runs at a time per server, and other transactions wait for it, but not without end.
  * Only the start of a server loads the whole catalog. That may take several FDB transactions, so it repeats what changed in the meantime in the same way. If it took more than one and the rows do not fit together, a schema change may have come between two pieces of a row, so it begins again for a limited time. With only one transaction the rows are damaged (`XX001`).
  * A reload also reads the [format version](storage.md#changing-a-stored-format). A server that does not know it refuses every further transaction. Every transaction that creates a database or reserves OIDs reads it too, with a conflict range, because no reload comes before it.
  * If reading the range becomes too slow for very large catalogs, a log of changes ordered by versionstamp replaces it (Milestone 9).

## Which transactions a schema change aborts

Records: [ADR-0024](decisions/0024-schema-changes-abort-only-users.md), [ADR-0056](decisions/0056-drop-reads-its-dependents.md)

A conflict range on the single global key would abort every running write transaction on every DDL anywhere in the cluster, which PostgreSQL's parallel regression schedule would trigger constantly. So every object and every name has a [key of its own](storage.md#key-layout).

* The binder records every object a statement used and every name it looked up, **including names that were not found**. `tenax-txn` adds read-conflict ranges on the matching schema and name keys. It does not need to read those keys. It is told which version the catalog had: if the snapshot was renewed between the lookup and this moment, nothing has checked those keys in between, and the lookup must be repeated.
* **Names of objects as values,** such as `'t'::regclass`, are looked up while a statement is bound, while it runs and while its rows are written for the client. Each of these lookups is a use too, also when nothing was found and when the statement fails. The uses are declared after each of these steps, before the client is told anything that could be committed. If the snapshot was renewed in between, the same names must still lead to the same objects, or the transaction fails with `40001`. A result that goes on after a [pause](server.md#life-of-a-connection), or a cursor, shows the names of the renewed snapshot for objects that it has not named yet. Built-in names never change, so they are looked up first and are never a use; any other name is looked up in `pg_catalog` as in every other schema of the search path, because a superuser can move objects there.
* **The one exception: functions and types of users,** which the cache does not hold yet. A write transaction that looks one up as a value (`'mood'::regtype`) or calls such a function conflicts with every `CREATE` or `DROP` of a function, or of a type, in the same database, whatever its name is. This ends when the cache holds them ([Milestone 12.1](plan/milestone-12.1.md)).
* **A schema change also declares every object and name that it changes itself.** Otherwise two transactions could both rename one table.
* Every DDL transaction writes the schema and name keys of everything it creates, changes or drops, and bumps `\xff/metadataVersion`, all with atomic versionstamp mutations in the same FDB transaction as its catalog mutations. If it commits first, exactly the write transactions that depended on those objects or names abort with `40001`, and none can write stale-schema rows.
* "Changes" means every object whose cached form is different afterwards, also one that is only affected indirectly. Otherwise [reloading](#the-catalog-and-its-cache) would miss it.
* Dependencies count as uses: a statement on a table also depends on that table's indexes, constraints, and any views, types or functions it was bound through.
* **A schema change that is refused because of dependents reads them from FDB,** not from the cache, with a read-conflict range on the `pg_depend` entries of its object. Otherwise a `CREATE VIEW` that commits just before a `DROP TABLE` would leave a view without its table. The same holds for "is this table empty" and "does this schema contain anything".

## Views

* **A view is stored as the text of its query,** in `pg_rewrite.ev_action`, with a [version](decisions/0048-stored-format-versions.md). Beside the text stand the OID, schema, name and columns that each table of the query had when the view was made. Each statement binds the text again against exactly these, so a view follows its tables when they or their columns are renamed or moved, and never sees columns that were added later.
* **Constants whose meaning depends on the session,** such as `'today'::date` or `'t'::regclass`, are stored with the value that they had when the view was made, as in PostgreSQL.
* **`pg_get_viewdef` writes the query from its meaning, not from the stored text.** It shows the names that hold now.
* The columns that a view uses are in `pg_depend`, under its rule in `pg_rewrite`, as in PostgreSQL. `DROP` and `ALTER TABLE` read them there.
* **A CHECK, an index expression, an index predicate and a column default are stored as SQL text,** what the user wrote, with constants whose meaning depends on the session frozen to their values and `regclass` objects stored by OID. Such a text keeps its meaning while the types of its columns stay, because it may only call built-in functions.
* **`ALTER COLUMN TYPE` writes such a text again from its meaning** under the types of that moment, with the implicit casts written out, and binds the result under the new types. A default is written from its value: an untyped literal takes the old type of its column without its length, and the value must be castable to the new type by assignment.
* A built-in view, such as `information_schema.sequences`, keeps its SQL text in the program; its columns use the base types of the `information_schema` domains with their modifiers and collations, and the privilege conditions of PostgreSQL are left out until privileges exist.

## Creating a cluster and a database

* **The cluster** is started in one transaction: the format version, the counter for OIDs and the shared catalog tables. Two servers may try it at once, and starting again changes nothing.
* **OIDs** come in blocks from one counter for the whole cluster, in a short transaction of their own, beginning with 16384. A block that is not used up is lost. No OID is given out twice.
* **A new database** does not fit into one transaction. The rows of its catalog are written first, in several transactions under a new OID, where nobody looks. Its row in `pg_database` comes last, in one transaction that also checks that the name is still free. So a database is listed only when it is whole, and of several creators of one name exactly one wins. If a creator dies, its rows stay under an OID that is never used again. Nothing removes them yet.
* **`CREATE DATABASE` cannot be undone,** so it runs only outside a transaction block, as in PostgreSQL. A cancel or a timeout ends it until its last commit begins. `template0` and `template1` exist only as names: a new database is always made from PostgreSQL's catalog data, never copied.
* **Sessions and drops use keys of their own.** A server keeps one [session key](storage.md#key-layout) `("sys", "s", database, server)` for every database it has a session in; the catalog task writes it with the first session there in the transaction that reads the `pg_database` row with a conflict, and the last session, the end of the server or the removal of a dead server's record removes it. `DROP DATABASE` reads the keys of its database with a conflict, waits for other sessions to leave, then clears the row and everything under the database's prefix in one transaction; a login that finds its cached database gone forgets the catalog and enters a database of the same name if one was made meanwhile.

## Using `tenax-catalog`

A server has one `Cache` for each database that it serves, and one `OidSource`. Its sessions `share` both. Every SQL transaction has a `TxnCatalog` beside its `ActiveTxn`.

| To | Call |
|---|---|
| Begin a cluster or a database | `start_cluster`, `create_database` |
| Find a database by its name | `find_database`, which gives its OID and says whether it is complete |
| Load the catalog of a database | `Cache.open`, `share`, `release` |
| Give out OIDs | `OidSource.new`, `share`, `release` |
| Begin and end with a transaction | `TxnCatalog.open`, `close` |
| Look something up | `look_up`, with a function that calls `named`, `object` and `indexes_of`. It may run more than once, so it must do nothing else |
| Look a name up in the middle of other work | `refresh` first, then `oid_named`, `name_of` and `built_in_named` with a `Uses` of your own, and `declare_used` at the end of that work |
| Change the schema | `create_schema`, `create_table`, `create_view`, `create_index`, `rename_relation`, `rename_column`, `rename_schema`, `move_relation`, `add_column`, `drop_column`, `change_column_type`, `set_column_default`, `set_column_not_null`, `drop`, `drop_relation`, `drop_schema`, each with the number of its command |
| Empty tables | `truncate`. It changes no catalog row, but counts as a change of each table: who only looked a table up may have written to it. It also declares all their rows as read, so a writer that commits first aborts it |
| Go back to a savepoint | `TxnCatalog.rollback_to`, which also rolls back the `ActiveTxn`. While the transaction rests: `forget_since` beside `RestingTxn.rollback_to` |
| Raise the format version | `raise_format_version` |

* **Every lookup is declared as a use,** by `look_up` itself or by `declare_used`. What it returns holds until the next `look_up` or `refresh`. An object is an unchangeable version that the caller releases.
* **Limits.** As in PostgreSQL, a table or view has at most 1,600 columns, and an index or primary key at most 32, included ones counted (`54011`).
* **Errors.** `Error.sqlstate` gives PostgreSQL's code. The binder writes the message from the names in the error.
* **Settings.** `Settings` holds every time and size, so tests can change them.

## Online schema changes

Record: [ADR-0025](decisions/0025-online-schema-changes.md)

Inline DDL handles small tables fitting within FDB's 10 MB mutation limit in Phase 1. For arbitrary-size tables in Phase 2, schema changes that backfill indexes or validate constraints execute through an explicit four-state online schema machine, after Google's F1, coordinated via the table's [schema key](#which-transactions-a-schema-change-aborts):

`ABSENT` → `DELETE_ONLY` → `WRITE_ONLY` → `PUBLIC`

Every state transition writes the table's schema key and bumps `\xff/metadataVersion`, so a write transaction bound to an earlier state cannot commit after it. The coordinator also waits for a drain window exceeding the 5 seconds that FDB keeps a version (a transaction may live longer, but it then checks the table's schema key when it renews) before the next transition, as a second line of defence. (With schema-key fencing, `DELETE_ONLY` and the drain wait may be redundant. Remove them only if `pkg/verify` proves it, and record the result as an ADR.) Resumable backfill workers scan the primary-key range in bounded FDB transactions (e.g., 1,000 rows / 1 MB per txn) writing idempotent index entries while live `WRITE_ONLY` nodes maintain new mutations concurrently.

## Sources

* FoundationDB Layer Design & Metadata Version Key: https://pierrez.github.io/fdb-book/develop_layer/tips.html
* Google F1 Online Asynchronous Schema Change Paper: https://research.google/pubs/online-asynchronous-schema-change-in-f1/

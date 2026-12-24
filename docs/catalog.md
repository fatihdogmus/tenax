# Catalog and DDL

How schema information is stored, cached and changed while other transactions run. This covers `tenax-catalog`.

Related: [postgres-compatibility.md](postgres-compatibility.md) for where the catalog data comes from (D2), [storage.md](storage.md) for the schema and name keys.

## D8. Transactional FDB catalog with per-object schema fencing

Store all catalog tables in FDB. `\xff/metadataVersion` tells a node *whether its cache is fresh*; per-object schema keys decide *which transactions a DDL aborts*. A conflict range on the single global key would abort every running write transaction on every DDL anywhere in the cluster, which PostgreSQL's parallel regression schedule would trigger constantly.
* Every SQL transaction **snapshot-reads `\xff/metadataVersion`** at startup (no conflict range), that is, when it takes its read version (D6). FDB returns it with the read version, so this adds no storage read, and it proves whether the cached catalog is current at that read version.
* The binder records every object a statement used and every name it looked up, **including names that were not found**. `tenax-txn` adds read-conflict ranges on the matching schema and name keys (D4). It does not need to read those keys.
* Every DDL transaction writes the schema and name keys of everything it creates, changes or drops, and bumps `\xff/metadataVersion`, all with atomic versionstamp mutations in the same FDB transaction as its catalog mutations. If it commits first, exactly the write transactions that depended on those objects or names abort with `40001`, and none can write stale-schema rows.
* Dependencies count as uses: a statement on a table also depends on that table's indexes, constraints, and any views, types or functions it was bound through.
* Temporary objects live in the session's own overlay and never bump `\xff/metadataVersion`.
* Maintain a **transaction-local catalog overlay** layered over the node's cached snapshot so uncommitted DDL (`BEGIN; CREATE TABLE t...; INSERT INTO t...; ROLLBACK;`) is visible only inside its own transaction and disappears cleanly on rollback or savepoint abort.
* Cached prepared statements and query plans record the `metadataVersion` under which they were bound and re-bind automatically whenever `metadataVersion` advances.
  * They also re-bind when the transaction's own catalog overlay changes, through DDL or `ROLLBACK TO SAVEPOINT`. Uncommitted DDL does not move `metadataVersion`.
  * If a prepared statement would now return other columns, it fails with `0A000`, "cached plan must not change result type", as in PostgreSQL.
* Phase 1 reloads the full catalog snapshot on version change; Phase 2 upgrades to per-object incremental cache invalidation.

## D15. Online DDL via F1 / Record-Layer Schema State Machine (Phase 2)

Inline DDL handles small tables fitting within FDB's 10 MB mutation limit in Phase 1. For arbitrary-size tables in Phase 2, schema changes that backfill indexes or validate constraints execute through an explicit four-state online schema machine coordinated via the table's schema key (D8):

`ABSENT` → `DELETE_ONLY` → `WRITE_ONLY` → `PUBLIC`

Every state transition writes the table's schema key and bumps `\xff/metadataVersion`, so a write transaction bound to an earlier state cannot commit after it. The coordinator also waits for a drain window exceeding FDB's 5-second transaction lifetime before the next transition, as a second line of defence. (With schema-key fencing, `DELETE_ONLY` and the drain wait may be redundant. Remove them only if `pkg/verify` proves it, and record the result as an ADR.) Resumable backfill workers scan the primary-key range in bounded FDB transactions (e.g., 1,000 rows / 1 MB per txn) writing idempotent index entries while live `WRITE_ONLY` nodes maintain new mutations concurrently.

## Sources

* FoundationDB Layer Design & Metadata Version Key: https://pierrez.github.io/fdb-book/develop_layer/tips.html
* Google F1 Online Asynchronous Schema Change Paper: https://research.google/pubs/online-asynchronous-schema-change-in-f1/

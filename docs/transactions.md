# Transactions

How SQL transactions map to FoundationDB, what happens when a commit's outcome is unknown, and how sequences work. This covers `tenax-txn`.

Related: [foundationdb.md](foundationdb.md) for the limits, [storage.md](storage.md) for the key layout, [future/long-transactions.md](future/long-transactions.md) for lifting the 5-second and 10 MB limits.

**In short:** every SQL transaction is one FoundationDB transaction. It reads from one point in time and keeps its writes in memory until `COMMIT`. Nothing ever waits for a lock: when two transactions get in each other's way, the first to commit wins, and the other gets error `40001`. A *conflict range* is how FoundationDB is told about this: a commit fails if a key in one of the transaction's read-conflict ranges was written, or covered by another transaction's write-conflict range, since the transaction took its view of the data.

* [Isolation and the view of the data](#isolation-and-the-view-of-the-data)
* [Row locks](#row-locks)
* [Foreign keys](#foreign-keys)
* [Automatic retry](#automatic-retry)
* [Limits and `COPY`](#limits-and-copy)
* [Writes and savepoints](#writes-and-savepoints)
* [Unknown commits](#unknown-commits)
* [Sequences](#sequences)

## Isolation and the view of the data

Records: [ADR-0025](decisions/0025-one-foundationdb-transaction.md), [ADR-0026](decisions/0026-always-strictly-serializable.md), [ADR-0074](decisions/0074-view-at-first-statement.md)

Every SQL transaction maps directly to a single FDB transaction through v1.0.

* All isolation levels execute with FDB's strict serializability. `SHOW transaction_isolation` reports the level the client asked for (default `read committed`), as PostgreSQL does.
* **The view of the data begins at the first statement, not at `BEGIN`,** as in PostgreSQL. `BEGIN`, `SET` and `SHOW` do not fetch the read version. Idle time after `BEGIN` therefore does not count towards the 5 seconds.
* Commit-time conflicts map to SQLSTATE `40001` (`serialization_failure`).
* Keep `tenax-txn` and `tenax-storage` capability interfaces cleanly decoupled from raw FDB handles, so that [long transactions](future/long-transactions.md) can be added after v1.0 without altering the binder, planner, or executor ([ADR-0058](decisions/0058-long-transactions-later.md)).

## Row locks

Records: [ADR-0027](decisions/0027-row-locks-conflict.md), [ADR-0076](decisions/0076-skip-locked-opt-in.md)

Row-locking clauses conflict instead of waiting.

* `SELECT ... FOR UPDATE` / `FOR NO KEY UPDATE` adds a read *and* a write conflict range on each returned row's key, so two transactions locking the same row cannot both commit; the loser gets `40001`. `FOR SHARE` / `FOR KEY SHARE` adds only the read conflict range.
* A transaction that only locked rows with `FOR UPDATE` or `FOR NO KEY UPDATE` counts as a writing one, although it changed nothing: FoundationDB checks it for conflicts, and it writes its [marker](#unknown-commits). One that only used `FOR SHARE` or `FOR KEY SHARE` counts as reading, because it promises nothing after it ends.
* `NOWAIT` and `SKIP LOCKED` raise `0A000`, because silently ignoring them would break job queues.
* **`SKIP LOCKED` has an opt-in:** `SET tenax.skip_locked = for_update` treats the clause like plain `FOR UPDATE`. It does **not** skip: workers that ask for the next job at the same time get the same one, and all but one fail with `40001` at `COMMIT`. The data stays right, but more workers do not make a queue faster, and work outside the database may be done twice. The user documentation must say so. `NOWAIT` has no opt-in.
* Rows that were only read ahead, and not returned or passed over by `OFFSET`, never cause a conflict.

## Foreign keys

Record: [ADR-0077](decisions/0077-foreign-key-reference-key.md)

Foreign key checks conflict only with changes of the key. Rows are stored under one key each ([key layout](storage.md#key-layout)), so an ordinary read of the parent would make every new order fail when someone changes the customer's phone number. Instead:

* A check that finds the parent reads it without a conflict range, and adds a read-conflict range on the parent's [reference key](storage.md#key-layout), which means "this parent key exists". Nothing is ever stored there.
* Deleting a referenced parent, or changing its referenced columns, adds a write-conflict range on that reference key. Other updates of the parent abort nobody.
* A check that finds no parent, and the search for children when a parent is deleted, use ordinary reads with conflict ranges.
* `pkg/verify` must prove this protocol in Milestone 2, before Milestone 5 uses it. If the proof fails, checks use ordinary reads, and the needless `40001` errors become a known limit.

## Automatic retry

Record: [ADR-0075](decisions/0075-retry-only-whole-transactions.md)

Tenax repeats a transaction by itself only if all of this is true:

* the transaction is implicit, and the failed statement is its **only** statement;
* nothing about it has been sent to the client: no rows, command tags, notices or `COPY` messages.

Statements that arrive together, in one simple query or before one `Sync`, share one implicit transaction. Repeating only the last of them would lose the writes of the others while the client is told that all succeeded, so the client gets `40001` instead. YugabyteDB had this bug in every version until 2024 ([advisory](https://docs.yugabyte.com/stable/releases/techadvisories/ta-21297/)).

A repeat starts as if the first try had never happened:

* It takes a new read version, and `now()` is new too.
* Writes, `RETURNING` rows and notices of the failed try are dropped. Settings, prepared statements, temporary tables and catalog changes it made are undone.
* Sequence numbers it used stay used, so there may be gaps.
* The number of tries is limited, with deterministic jitter between them. After the last one the client gets `40001` once, and the session works on.

## Limits and `COPY`

Records: [ADR-0025](decisions/0025-one-foundationdb-transaction.md), [ADR-0030](decisions/0030-copy-all-or-nothing.md)

* Exceeding FDB's ~5-second duration limit raises a clear transaction-timeout / `40001`-class error.
* **`COPY` is all-or-nothing by default**, inside or outside an explicit transaction. If it exceeds the 10 MB limit it fails, writes nothing, and its `HINT` names both opt-ins below.
* **Chunked `COPY` is opt-in**, per session with `SET tenax.copy_chunked = on` or per statement with `COPY t FROM STDIN WITH (CHUNKED true)`; the statement option wins. It loads in bounded FDB transactions (about 1 MB each). If it fails partway, earlier chunks stay, and the error reports how many rows were committed.
* Chunked `COPY` inside an explicit `BEGIN ... COMMIT` block is an error, never a silent break of atomicity.
* Phase 2 adds [online schema changes](catalog.md#online-schema-changes) and batched auto-commit DML execution modes for bulk maintenance.

## Writes and savepoints

Record: [ADR-0031](decisions/0031-write-buffer.md)

All mutations wait inside the SQL node, in an ordered in-memory map tagged with `(savepoint_depth, statement_id)`.

* Reads merge FDB reads with buffer entries having `statement_id < current_statement_id` (ensuring `INSERT INTO t SELECT * FROM t` terminates and failed statements leave zero partial writes).
* Savepoints push/pop buffer layers cleanly. **`ROLLBACK TO SAVEPOINT` drops writes but never read-conflict ranges:** the client has already seen those values and may act on them, so forgetting the reads would allow wrong results.

## Unknown commits

Record: [ADR-0032](decisions/0032-commit-marker-and-fence.md)

After some errors nobody knows whether the commit happened: `commit_unknown_result`, `transaction_timed_out`, `cluster_version_changed`, and any commit cancelled after it was sent. So every read-write transaction leaves a *marker* that proves its commit. Finding no marker is not enough by itself: the original commit may still be in flight and land after the check, so a retry could apply the write twice. The resolver therefore **fences** the original.

1. Every read-write transaction generates a unique `(txn_id, epoch_bucket)`, writes `("sys", "m", shard_byte, epoch_bucket, txn_id) -> 0x01` (where `shard_byte = hash(txn_id) as u8`, spreading marker writes uniformly across all FDB shards), and adds a **read-conflict range on its own marker key**.
2. A background sweeper periodically range-clears expired `epoch_bucket` ranges older than retention window `R` (default 15 minutes) and **atomically** advances `("sys", "m_gc_watermark")` to the highest cleared bucket.
3. On an ambiguous outcome, the SQL node receives a `linear CommitUnknownToken` and must resolve it in a fresh **read-write** transaction reading both `("sys", "m_gc_watermark")` and the marker key:
   * **If `txn_epoch <= gc_watermark`:** The marker may have been swept while this node was partitioned. **Fail closed:** report SQLSTATE `08007` (`transaction_resolution_unknown`) and close the client connection. Never assume uncommitted and never retry.
   * **Else if the marker is `0x01`:** The commit succeeded. Return `CommandComplete` to the client.
   * **Else if the marker is `0x00`:** An earlier attempt of this resolver already fenced the original. The commit did not and cannot happen.
   * **Else (marker absent):** Write `0x00` to the marker key and commit. Once that commits, the original can never commit, because its read conflict on the marker key now fails. Only then is it safe to repeat the transaction, if the rules of the [automatic retry](#automatic-retry) allow it, or to surface the error cleanly.
   * **If the resolver itself fails or is ambiguous:** Run it again (it is idempotent) until a bounded deadline, then fail closed with `08007` and close the connection.
4. `SimKvStore` must model ambiguous commits that land *late*, after the client has seen the error, and `tenax-fdb-wire` must not rely on `libfdb_c`'s internal in-flight check.

**Compile-time safety.** Transaction handles (`linear struct ActiveTxn`) and ambiguous commit tokens (`linear struct CommitUnknownToken`) are `linear` types: forgetting to commit or abort a transaction, or to resolve an ambiguous commit, is a compile error (`linear_not_consumed`).

## Sequences

Record: [ADR-0033](decisions/0033-sequence-blocks.md)

* `nextval()` draws from a node-local pre-allocated range (e.g., 1,000 values) reserved via a short, separate FDB transaction so concurrent inserts never contend on a single counter key.
* **A sequence that the open transaction created or altered is served inside that transaction,** from its write buffer and without a block. A separate transaction could not see it, so `BEGIN; CREATE TABLE t (id serial, ...); INSERT INTO t ...` would fail. After a rollback the sequence is as it was before.
* `setval()`, `ALTER SEQUENCE` and `DROP SEQUENCE` atomically increment the sequence's `seq_epoch`. `setval()` commits at once in its own short transaction, so it survives a rollback, as in PostgreSQL. The node also drops its cached block, so the next `nextval()` continues from the new value even in the same transaction. `setval()` does **not** touch `\xff/metadataVersion` or any schema key, so it aborts no other transaction. `ALTER`/`DROP SEQUENCE` are DDL and also follow the [rules for schema changes](catalog.md#which-transactions-a-schema-change-aborts).
* The first `nextval()` on a sequence in each transaction snapshot-reads the sequence key. If the epoch has advanced, the node discards its cached block before serving a value. Every transaction that starts after a `setval`/`RESTART` commits therefore sees it, on every SQL node, at the cost of one small read that can run in parallel with the statement's other reads.

# Transactions

How SQL transactions map to FoundationDB, what happens when a commit's outcome is unknown, and how sequences work. This covers `tenax-txn`.

Related: [foundationdb.md](foundationdb.md) for the limits, [storage.md](storage.md) for the key layout, [future/long-transactions.md](future/long-transactions.md) for lifting the 5-second and 10 MB limits.

## D6. Strictly 1:1 FDB transactions through v1.0, with ACID-safe bulk boundaries

Map every SQL transaction directly to a single FDB transaction through v1.0.
* All isolation levels execute with FDB's strict serializability. `SHOW transaction_isolation` reports the level the client asked for (default `read committed`), as PostgreSQL does.
* Commit-time conflicts map to SQLSTATE `40001` (`serialization_failure`).
* **Row-locking clauses conflict instead of waiting.** `SELECT ... FOR UPDATE` / `FOR NO KEY UPDATE` adds a read *and* a write conflict range on each returned row's key, so two transactions locking the same row cannot both commit; the loser gets `40001`. `FOR SHARE` / `FOR KEY SHARE` adds only the read conflict range. `NOWAIT` and `SKIP LOCKED` raise `0A000`, because silently ignoring them would break job queues.
* Implicit single-statement transactions (autocommit) retry automatically with deterministic jitter **only if no result rows have been flushed to the client yet**.
* Exceeding FDB's ~5-second duration limit raises a clear transaction-timeout / `40001`-class error.
* **Bulk `COPY` & DDL boundaries:**
  * **`COPY` is all-or-nothing by default**, inside or outside an explicit transaction. If it exceeds the 10 MB limit it fails, writes nothing, and its `HINT` names both opt-ins below.
  * **Chunked `COPY` is opt-in**, per session with `SET tenax.copy_chunked = on` or per statement with `COPY t FROM STDIN WITH (CHUNKED true)`; the statement option wins. It loads in bounded FDB transactions (about 1 MB each). If it fails partway, earlier chunks stay, and the error reports how many rows were committed.
  * Chunked `COPY` inside an explicit `BEGIN ... COMMIT` block is an error, never a silent break of atomicity.
  * Phase 2 adds F1 online DDL (D15) and batched auto-commit DML execution modes for bulk maintenance.
* Keep `tenax-txn` and `tenax-storage` capability interfaces cleanly decoupled from raw FDB handles so the post-v1.0 Percolator MVCC/write-intent slow path ([future/long-transactions.md](future/long-transactions.md)) can drop in without altering the binder, planner, or executor.

## D7. Write buffer, `linear` commit tokens, shard-prefixed markers & fail-closed GC watermark

Buffer all mutations inside the SQL node in an ordered in-memory map tagged with `(savepoint_depth, statement_id)`.
* Reads merge FDB reads with buffer entries having `statement_id < current_statement_id` (ensuring `INSERT INTO t SELECT * FROM t` terminates and failed statements leave zero partial writes).
* Savepoints push/pop buffer layers cleanly.
* **Compile-time `linear` safety:** Transaction handles (`linear struct ActiveTxn`) and ambiguous commit tokens (`linear struct CommitUnknownToken`) are `linear` types—forgetting to commit/abort a transaction or resolve an ambiguous commit is a compile error (`linear_not_consumed`).
* **Ambiguous commit protocol.** Applies to `commit_unknown_result`, `transaction_timed_out`, `cluster_version_changed`, and any commit cancelled after it was sent. Finding no marker is not enough by itself: the original commit may still be in flight and land after the check, so a retry could apply the write twice. The resolver therefore **fences** the original.
  1. Every read-write transaction generates a unique `(txn_id, epoch_bucket)`, writes `("sys", "m", shard_byte, epoch_bucket, txn_id) -> 0x01` (where `shard_byte = hash(txn_id) as u8`, spreading marker writes uniformly across all FDB shards), and adds a **read-conflict range on its own marker key**.
  2. A background sweeper periodically range-clears expired `epoch_bucket` ranges older than retention window `R` (default 15 minutes) and **atomically** advances `("sys", "m_gc_watermark")` to the highest cleared bucket.
  3. On an ambiguous outcome, the SQL node receives a `linear CommitUnknownToken` and must resolve it in a fresh **read-write** transaction reading both `("sys", "m_gc_watermark")` and the marker key:
     * **If `txn_epoch <= gc_watermark`:** The marker may have been swept while this node was partitioned. **Fail closed:** report SQLSTATE `08007` (`transaction_resolution_unknown`) and close the client connection. Never assume uncommitted and never retry.
     * **Else if the marker is `0x01`:** The commit succeeded. Return `CommandComplete` to the client.
     * **Else if the marker is `0x00`:** An earlier attempt of this resolver already fenced the original. The commit did not and cannot happen.
     * **Else (marker absent):** Write `0x00` to the marker key and commit. Once that commits, the original can never commit, because its read conflict on the marker key now fails. Only then is it safe to auto-retry an implicit transaction (if no rows were sent) or surface the error cleanly.
     * **If the resolver itself fails or is ambiguous:** Run it again (it is idempotent) until a bounded deadline, then fail closed with `08007` and close the connection.
  4. `SimKvStore` must model ambiguous commits that land *late*, after the client has seen the error, and `tenax-fdb-wire` must not rely on `libfdb_c`'s internal in-flight check.

## D9. Block-cached sequences with epoch-fenced admin operations

* `nextval()` draws from a node-local pre-allocated range (e.g., 1,000 values) reserved via a short, separate FDB transaction so concurrent inserts never contend on a single counter key.
* `setval()`, `ALTER SEQUENCE` and `DROP SEQUENCE` atomically increment the sequence's `seq_epoch`. `setval()` does **not** touch `\xff/metadataVersion` or any schema key, so it aborts no other transaction. `ALTER`/`DROP SEQUENCE` are DDL and also follow D8.
* The first `nextval()` on a sequence in each transaction snapshot-reads the sequence key. If the epoch has advanced, the node discards its cached block before serving a value. Every transaction that starts after a `setval`/`RESTART` commits therefore sees it, on every SQL node, at the cost of one small read that can run in parallel with the statement's other reads.

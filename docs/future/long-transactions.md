# After v1.0: long transactions and lock waiting (Percolator-style MVCC)

How to add **transactions over 5 seconds on data that others change, arbitrary-size (>10 MB) atomic transactions, and PostgreSQL lock-waiting semantics (`READ COMMITTED`, `SELECT ... FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`)** after v1.0 without rewriting `tenax-parser`, `tenax-binder`, `tenax-planner`, or `tenax-executor`.

The owner decides after Milestone 7 whether this moves earlier.

Record: [ADR-0040](../decisions/0040-long-transactions-later.md)

## Capability boundaries kept ready from Phase 1

To make this additive rather than a rewrite, `tenax-txn` and `tenax-storage` enforce two boundaries starting in Milestone 2:
1. `tenax-executor` never calls raw FDB APIs directly; it calls `tenax-txn::TxnContext` capability methods (`get`, `scan`, `put`, `delete`, `lock_row`, `refresh_statement_snapshot`).
2. Every row key payload produced by the [row codec](../storage.md#key-and-row-encoding) includes a version header byte so MVCC-encoded values/intents can coexist with v1.0 unversioned rows via online format upgrade.

## Dual-path execution model

Keep v1.0's 1:1 FDB transaction as the **fast path** (zero extra overhead for short OLTP work). Route a transaction onto the **Percolator slow path** automatically (or on explicit escalation) when any of the following occur:
* The transaction requests row-level locking (`SELECT ... FOR UPDATE` / `FOR SHARE` / `NOWAIT` / `SKIP LOCKED`).
* Buffered writes cross a promotion threshold (e.g., 4 MB, well below FDB's 10 MB limit).
* The session explicitly enables long-transaction mode. Being open for long is no reason by itself, because v1.0 already [renews the snapshot](../transactions.md#renewing-the-snapshot) of a transaction whose data nobody changes.
* A `READ COMMITTED` statement encounters contention requiring lock-wait and re-evaluation rather than `40001`.

## Storage schema on FDB

Add three keyspaces inside FDB:

```
txn record:      ("sys", "ptxn", shard_byte, txn_id)                           -> { state: PENDING | COMMITTED(commit_ts) | ABORTED,
                                                                                   heartbeat_ts, priority, isolation }
write intent:    (db, "i", table_oid, pk_cols...)                              -> { txn_id, start_ts, lock_mode: EXCLUSIVE | SHARED,
                                                                                   staged_value_or_tombstone }
mvcc version:    (db, "h", table_oid, pk_cols..., inv(commit_ts))              -> versioned row payload (or tombstone)
```

* **Timestamps (`start_ts`, `commit_ts`):** Sourced from FDB's own strictly monotonic 64-bit read/commit versionstamps (no external HLC or TrueTime clock hardware required, because FDB's sequencer already provides a strictly serializable cluster-wide logical clock).

## Protocol mechanics

1. **Staging writes (arbitrary size & duration):** Instead of holding all mutations in SQL-node RAM until one 10 MB FDB commit, the slow path writes **write-intent keys** directly into FDB in bounded FDB sub-transactions (e.g., 2 MB batches), each referencing the transaction's single `txn_record` (`state = PENDING`).
2. **Liveness & heartbeats:** While a slow-path transaction is open past 5 seconds, the owning SQL node periodically updates `heartbeat_ts` on its `txn_record` in a tiny FDB transaction (e.g., every 1 second).
3. **Atomic commit point:** `COMMIT` executes a single atomic FDB transaction that verifies `txn_record.state == PENDING` and flips it to `COMMITTED(commit_ts)` using FDB's atomic versionstamp. At that exact instant, all staged intents across the entire cluster become logically committed—even if the transaction wrote gigabytes over 20 minutes.
4. **Async intent resolution & MVCC reads:**
   * After `COMMIT`, the SQL node asynchronously converts intents into `mvcc version` entries at `inv(commit_ts)` and deletes the intent keys.
   * Any reader encountering an unresolved intent checks the intent's `txn_record`:
     * If `COMMITTED(ts)` with `ts <= reader_read_ts`: treat the intent's value as visible (and optionally help resolve it).
     * If `ABORTED`: ignore the intent (and clean it up).
     * If `PENDING` and `heartbeat_ts` is expired beyond TTL: abort the dead transaction by atomically flipping `txn_record` to `ABORTED` (preventing stuck locks after a SQL-node crash).
     * If `PENDING` and alive: wait using **FDB watches** on the `txn_record` key, with one task watching for many transactions ([the thread rule](../foundationdb.md#the-client)) (or fail immediately for `NOWAIT`, or skip the row for `SKIP LOCKED`), with cycle/deadlock detection via a lightweight wait-for graph or wound-wait timestamp priority.
5. **PostgreSQL `READ COMMITTED` re-evaluation:** For `READ COMMITTED`, each statement acquires a fresh FDB read version (`statement_ts`). If an `UPDATE`/`DELETE`/`SELECT FOR UPDATE` waits on a live intent that subsequently commits, the executor re-fetches the newly committed row version and re-evaluates the `WHERE` predicate (matching PostgreSQL's `EvalPlanQual` semantics).
6. **MVCC Garbage Collection:** A background GC worker tracks the minimum active `start_ts` across all live `PENDING` transactions (minus a configurable snapshot retention window) and range-deletes superseded `mvcc version` keys older than the watermark.
7. **Fast-path ↔ Slow-path interoperability:** Fast-path 1:1 FDB transactions check the intent prefix `(db, "i", ...)` alongside the primary row key in the same FDB transaction—if an active slow-path intent is present, the fast-path transaction either aborts with `40001` or escalates onto the slow-path wait queue.

## Required verification before shipping

Adding a custom MVCC intent protocol re-introduces distributed failure modes that FDB alone shielded v1.0 from. Shipping it requires dedicated `pkg/verify`, Blood multi-node DST, and `fdbserver` 8.0 simulation proofs covering:
* Heartbeat expiration vs. slow-node pauses (ensuring a partitioned SQL node whose `txn_record` was aborted by a peer can never later flip `PENDING → COMMITTED`).
* Deadlock detection / wound-wait liveness under circular multi-row `FOR UPDATE` contention.
* MVCC GC watermark safety against long-running read-only snapshots.
* PostgreSQL's [isolation tests](../testing.md#isolation-tests) about waiting for locks, which then become a gate for Tenax.

## Sources

* Percolator Paper (Large-scale Incremental Processing Using Distributed Transactions): https://research.google/pubs/large-scale-incremental-processing-using-distributed-transactions-and-notifications/

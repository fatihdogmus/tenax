# Storage

How rows and indexes become FoundationDB keys and values. This covers `tenax-storage`.

Related: [foundationdb.md](foundationdb.md) for key and value size limits, [transactions.md](transactions.md) for markers and sequences, [catalog.md](catalog.md) for schema and name keys.

## D4. Key layout, random keyless row IDs, and Phase 2 write-sharding

Cluster table rows by primary key so point lookups take one FDB read and prefix-related rows stay adjacent.

* **Keyless tables (no primary key):** Assign a **random 128-bit hidden row ID** (UUIDv4-style, sourced from Blood's injectable `Rng` capability so DST runs stay 100% deterministic). Do not use a monotonic counter—random IDs eliminate keyless insert hotspots with zero cross-node coordination.
* **Explicit primary keys:** Stored in true order-preserving sorted order in Phase 1 (enabling range scans and `ORDER BY pk` pushdowns).
* **Phase 2 hash-salting (write-hotspot mitigation):** Support optional/automatic bucketed key layout `(db, "t", table_oid, idx_id, salt_byte, cols...)` where `salt_byte = hash(key) % N` for hot sequential primary keys or timestamp indexes. Point lookups hash directly to one bucket; range scans merge `N` parallel FDB range streams in `tenax-executor`.

Canonical keyspace layout (every tuple component encoded with D5):

```
row:               (db, "t", table_oid, 1, pk_cols... [, chunk_no])                -> versioned row payload
secondary index:   (db, "t", table_oid, index_id, idx_cols..., pk_cols...)         -> empty or INCLUDE cols
unique index:      (db, "t", table_oid, index_id, idx_cols...)                     -> pk_cols
                   (if any indexed column is NULL, append pk_cols so NULLs never collide)
gin index (Ph. 3): (db, "t", table_oid, index_id, extracted_key, pk_cols...)       -> empty / posting metadata
catalog:           (db, "c", catalog_table_oid, key_cols...)                       -> versioned row payload
schema key:        (db, "v", "o", object_oid)                                      -> versionstamp of the last DDL on the object
name key:          (db, "v", "n", namespace_oid, kind, name)                       -> versionstamp of the last DDL that bound or freed the name
reference key:     (db, "r", table_oid, index_id, idx_cols...)                     -> never stored, only used in conflict ranges (D6)
sequence:          (db, "s", sequence_oid)                                         -> (next_block_start, seq_epoch)
txn marker:        ("sys", "m", shard_byte, epoch_bucket, txn_id)                  -> 0x01 committed | 0x00 fenced (never committed)
marker watermark:  ("sys", "m_gc_watermark")                                       -> u64 epoch_bucket
format version:    ("sys", "format")                                               -> the stored-format version of the cluster (D5)
schema job (Ph.2): ("sys", "ddl", job_id)                                          -> backfill checkpoint state
system metadata:   ("sys", ...)                                                    -> cluster-wide metadata
```

## D5. Order-preserving key codec & versioned row codec (`@budget`-gated)

Build a dedicated order-preserving key codec guaranteeing `encode(a) < encode(b)` bytewise if and only if `a < b` in SQL, supporting `ASC`/`DESC` and `NULLS FIRST`/`NULLS LAST` (including arbitrary-precision `numeric`). Build a separate versioned row codec addressed by column attribute number (`attnum`) so `ADD COLUMN` / `DROP COLUMN` require no table rewrite, plus transparent multi-chunk encoding for rows exceeding FDB's 100 kB value limit. Enforce `@budget(max_heap_allocs: 0, max_buffer_copies: 0)` on hot encode/decode routines so coding agents cannot introduce hidden allocations.

Every row payload starts with a version header byte, so that the design in [future/long-transactions.md](future/long-transactions.md) can be added without rewriting old rows.

**Changing a stored format.** During an upgrade, old and new servers share one database. If the new one writes something the old one misreads, data is lost.

* Everything Tenax stores has a versioned format: rows, keys, markers, sequences and schema jobs. A server that meets a version it does not know stops with an error and never guesses.
* The cluster has one format version, at `("sys", "format")`. Servers keep it with the cached catalog, and raising it bumps `\xff/metadataVersion`. Every write transaction adds a read-conflict range on it, so raising it also aborts writes of servers that have not noticed yet. Neither costs a read.
* A new server keeps writing the old format until every server is upgraded and the version is raised.
* The repository keeps example bytes of every format, and a test reads them. This catches a change that alters writing and reading together, which a round-trip test cannot see.
* Until the first release, the owner may decide to throw old data away instead.

## D16. Index families: B-tree (Phase 1) + GIN inverted indexes (Phase 3)

* **Phase 1:** Ordered B-tree indexes (unique, composite, partial, expression, `INCLUDE` covering columns) mapped directly onto FDB's sorted keyspace.
* **Phase 3:** GIN inverted indexes for `JSONB`, arrays, and full-text search mapped onto FDB as `(db, "t", table_oid, idx_id, extracted_key, pk_cols)`, maintained transactionally alongside row writes and backfilled via D15.

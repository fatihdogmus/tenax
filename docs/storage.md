# Storage

How rows and indexes become FoundationDB keys and values. This covers `tenax-storage`.

Related: [foundationdb.md](foundationdb.md#limits) for key and value size limits, [transactions.md](transactions.md) for markers and sequences, [catalog.md](catalog.md) for schema and name keys.

## Key layout

Records: [ADR-0010](decisions/0010-rows-by-primary-key.md), [ADR-0011](decisions/0011-hash-buckets.md), [ADR-0059](decisions/0059-key-layout-from-the-catalog.md), [ADR-0069](decisions/0069-one-database-can-be-restored.md)

Cluster table rows by primary key so point lookups take one FDB read and prefix-related rows stay adjacent.

* **Keyless tables (no primary key):** Assign a **random 128-bit hidden row ID** (UUIDv4-style, sourced from Blood's injectable `Rng` capability so DST runs stay 100% deterministic). Do not use a monotonic counter: random IDs eliminate keyless insert hotspots with zero cross-node coordination.
* **Explicit primary keys:** Stored in true order-preserving sorted order in Phase 1 (enabling range scans and `ORDER BY pk` pushdowns).
* **Phase 2 hash-salting (write-hotspot mitigation):** Support optional/automatic bucketed key layout `(db, "t", table_oid, idx_id, salt_byte, cols...)` where `salt_byte = hash(key) % N` for hot sequential primary keys or timestamp indexes. Point lookups hash directly to one bucket; range scans merge `N` parallel FDB range streams in `tenax-executor`.
* **The catalog says how keys are built.** Each table and index has a layout: the parts of its key, in order. Phase 1 knows one kind, which is the columns without a prefix. Only `tenax-storage` turns a layout into keys and ranges. The planner asks it which order a scan delivers. No other code may assume that a table is one unbroken range.
* **`serial` keeps its meaning.** Numbers grow as in PostgreSQL. A table whose key grows can take a hash prefix in Phase 2.

Canonical keyspace layout (every tuple component goes through the [key codec](#key-and-row-encoding)):

```
row:               (db, "t", table_oid, 1, pk_cols... [, chunk_no])                -> versioned row payload
secondary index:   (db, "t", table_oid, index_id, idx_cols..., pk_cols...)         -> empty, or format byte and INCLUDE cols
unique index:      (db, "t", table_oid, index_id, idx_cols...)                     -> format byte, pk_cols [, INCLUDE cols]
                   (if any indexed column is NULL, append pk_cols so NULLs never collide)
gin index (Ph. 3): (db, "t", table_oid, index_id, column_no, category [, extracted_key], pk_cols...) -> empty / posting metadata
catalog:           (db, "c", catalog_table_oid, key_cols...)                       -> versioned row payload
schema key:        (db, "v", "o", object_oid)                                      -> versionstamp of the last DDL on the object
name key:          (db, "v", "n", namespace_oid, kind, name)                       -> versionstamp of the last DDL that bound or freed the name
reference key:     (db, "r", table_oid, index_id, idx_cols...)                     -> never stored, only used in conflict ranges
children key:      (db, "k", constraint_oid, referenced_cols...)                   -> never stored, only used in conflict ranges
sequence:          (db, "s", sequence_oid)                                         -> (next_block_start, seq_epoch)
txn marker:        ("sys", "m", shard_byte, epoch_bucket, txn_id)                  -> 0x01 committed | 0x00 fenced (never committed)
marker watermark:  ("sys", "m_gc_watermark")                                       -> u64 epoch_bucket
format version:    ("sys", "format")                                               -> the stored-format version of the cluster
schema job (Ph.2): (db, "j", job_id)                                               -> backfill checkpoint state
cluster catalog:   ("sys", "c", catalog_table_oid, key_cols...)                    -> databases, roles, and the counter for new OIDs
server:            ("sys", "n", server_no)                                         -> start id, address, heartbeat
cancel mailbox:    ("sys", "x", server_no [, versionstamp])                        -> process number, secret
system metadata:   ("sys", ...)                                                    -> cluster-wide metadata
```

What the special keys are for: [schema and name keys](catalog.md#which-transactions-a-schema-change-aborts), [reference and children keys](transactions.md#foreign-keys), [sequences](transactions.md#sequences), [markers](transactions.md#unknown-commits), the [format version](#changing-a-stored-format), [schema jobs](catalog.md#online-schema-changes), and [servers and their mailboxes](foundationdb.md#cancel-requests).

**One database can be copied alone.** Everything that belongs to a database lies under its prefix, its OID is never used again, and no value under the prefix contains it. A test copies one prefix to another and compares the answers.

## Key and row encoding

Records: [ADR-0012](decisions/0012-key-encoding.md), [ADR-0013](decisions/0013-row-encoding.md), [ADR-0058](decisions/0058-room-in-the-stored-format.md), [ADR-0067](decisions/0067-rows-hold-every-column.md)

* **Keys:** A dedicated order-preserving key codec guarantees `encode(a) < encode(b)` bytewise if and only if `a < b` in SQL, supporting `ASC`/`DESC` and `NULLS FIRST`/`NULLS LAST` (including arbitrary-precision `numeric`).
* **Rows:** A separate versioned row codec is addressed by column attribute number (`attnum`), so `ADD COLUMN` / `DROP COLUMN` require no table rewrite. Large rows are split over several chunks transparently. The first chunk says how many there are. A reader that finds more or fewer reports damaged data. Deleting or shrinking a row clears each chunk by its own key, because clearing a range costs FoundationDB's RocksDB engine more. Ranges are cleared only for many rows at once, as in `TRUNCATE` and `DROP`.
* **A row holds every column, also those of its primary key.** Keys give order and identity. Equal values have equal key bytes even if they look different, so a key cannot always give back what was stored.
* **Faithful types.** A scan may take a column's value from a key only for these: `bool`, `int2`, `int4`, `int8`, `oid`, `text`, `varchar`, `name`, `bytea`, `uuid`, `date`, `time`, `timestamp`, `timestamptz`, and `numeric(p,s)` and `char(n)`, whose form follows from the column's definition. Not faithful are `numeric` without a scale, `float4`, `float8`, `interval`, and later `jsonb` and text with a collation that treats different strings as equal. One function decides this, and a new type is not faithful until a test shows that it is.
* **"Changed" means that the stored bytes changed,** not that the SQL values differ. Index entries, `INCLUDE` columns and `ON UPDATE CASCADE` follow this rule.
* **Descending order inverts the bytes.** That works because the key bytes of one value are never the beginning of those of another value of the same type. The mark for `NULL` is chosen from `NULLS FIRST` or `NULLS LAST` alone and never inverted.
* **No hidden allocations:** Enforce `@budget(max_heap_allocs: 0, max_buffer_copies: 0)` on hot encode/decode routines so coding agents cannot introduce hidden allocations.
* **Format byte:** Every row payload starts with one. So does the value of an index entry, unless it is empty, which means the oldest format. This leaves room for a mark of the commit that wrote the value, which [long transactions](future/long-transactions.md) need for old versions.
* **Room in keys and values:** The key of one row is never the beginning of another row's key, so a suffix can always be added. Tenax's own limits stay below those of FDB. They are internal sizes that tests can lower, not options for users:

| | FDB allows | Tenax allows |
|---|---|---|
| Key | 10,000 bytes | 8,000 bytes, else `54000` |
| Value, or one piece of a large row | 100,000 bytes | 90,000 bytes |
| One transaction, with keys and conflict ranges | 10,000,000 bytes | 9,000,000 bytes, else `54000` |

## Changing a stored format

Record: [ADR-0048](decisions/0048-stored-format-versions.md)

During an upgrade, old and new servers share one database. If the new one writes something the old one misreads, data is lost.

* Everything Tenax stores has a versioned format: rows, keys, markers, sequences and schema jobs. A server that meets a version it does not know stops with an error and never guesses.
* The cluster has one format version, at `("sys", "format")`. Servers keep it with the cached catalog, and raising it bumps `\xff/metadataVersion`. Every write transaction adds a read-conflict range on it, so raising it also aborts writes of servers that have not noticed yet. Neither costs a read.
* A new server keeps writing the old format until every server is upgraded and the version is raised.
* The repository keeps example bytes of every format, and a test reads them. This catches a change that alters writing and reading together, which a round-trip test cannot see.
* Until the first release, the owner may decide to throw old data away instead.

## Index families

Record: [B-tree indexes first](choices.md#b-tree-indexes-first)

* **Phase 1:** Ordered B-tree indexes (unique, composite, partial, expression, `INCLUDE` covering columns) mapped directly onto FDB's sorted keyspace.
* **Phase 3:** GIN inverted indexes for `JSONB`, arrays, and full-text search mapped onto FDB with the key [above](#key-layout), maintained transactionally alongside row writes and backfilled via [online schema changes](catalog.md#online-schema-changes). `category` says whether the entry is an ordinary element, a `NULL` element, an empty value or a `NULL` value, and only the first has an `extracted_key`. Without the last two, [some searches miss rows](https://github.com/postgres/postgres/blob/8aeee82acc8ace730fbc141bd33e2eeb2b258220/src/backend/access/gin/README).

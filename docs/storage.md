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
* **Changing a table's primary key moves its rows.** Adding or dropping one, also together with its column, rewrites every row and index entry in the statement's own transaction, so it works only on a table that fits the [transaction limit](#key-and-row-encoding).
* **A condition gives a list of ranges.** Today it has one range, or none if nothing can match. A comparison with a value that is longer than any key can be is not an error: the range's ends are cut to one byte more than the longest key. No row is lost or added, because no key is the beginning of such an end.
* **`serial` keeps its meaning.** Numbers grow as in PostgreSQL. A table whose key grows can take a hash prefix in Phase 2.

Canonical keyspace layout (every tuple component goes through the [key codec](#key-and-row-encoding)):

```
row:               (db, "t", table_oid, 1, pk_cols... [, chunk_no])                -> versioned row payload
secondary index:   (db, "t", table_oid, index_id, idx_cols..., pk_cols...)         -> empty, or format byte and INCLUDE cols
unique index:      (db, "t", table_oid, index_id, idx_cols...)                     -> format byte, pk_cols [, INCLUDE cols]
                   (if any indexed column is NULL and NULLs are distinct, append pk_cols so NULLs never collide)
gin index (Ph. 3): (db, "t", table_oid, index_id, column_no, category [, extracted_key], pk_cols...) -> empty / posting metadata
catalog:           (db, "c", catalog_table_oid, key_cols...)                       -> versioned row payload
schema key:        (db, "v", "o", object_oid)                                      -> versionstamp of the last DDL on the object, and its class
name key:          (db, "v", "n", namespace_oid, kind, name)                       -> versionstamp of the last DDL that bound or freed the name
table lock key:    (db, "v", "o", object_oid, 0x00, mode)                          -> never stored, only used in conflict ranges; the schema key itself is ACCESS EXCLUSIVE, mode 1 EXCLUSIVE, 2 SHARE ROW EXCLUSIVE, 3 SHARE, 4 SHARE UPDATE EXCLUSIVE
reference key:     (db, "r", table_oid, index_id, idx_cols...)                     -> never stored, only used in conflict ranges
children key:      (db, "k", constraint_oid, referenced_cols...)                   -> never stored, only used in conflict ranges
sequence:          (db, "s", sequence_oid)                                         -> (next_block_start, seq_epoch)
temporary owner:   ("sys", "t", server, session)                                   -> format byte, u32 OID of the session's temporary schema
temporary row:     ("sys", "t", server, session, table, 1, pk_cols...)             -> versioned row payload
temporary sequence: ("sys", "t", server, session, sequence, 0)                     -> (next_block_start, seq_epoch)
txn marker:        ("sys", "m", shard_byte, epoch_bucket, txn_id)                  -> 0x01 committed | 0x00 fenced (never committed)
marker watermark:  ("sys", "m_gc_watermark")                                       -> u64 epoch_bucket
renewal key:       ("sys", "renewal")                                              -> never stored, only used in conflict ranges
format version:    ("sys", "format")                                               -> the stored-format version of the cluster
schema job (Ph.2): (db, "j", job_id)                                               -> backfill checkpoint state
cluster catalog:   ("sys", "c", catalog_table_oid, key_cols...)                    -> databases, roles, and the counter for new OIDs
server:            ("sys", "n", server_no)                                         -> format, 16 random bytes of this start, u64 counter
cancel mailbox:    ("sys", "x", server_no)                                         -> versionstamp of the last request, for the watch
                   ("sys", "x", server_no, versionstamp)                           -> format, then one or more of (process number, secret length, secret)
lock owner:        ("sys", "l", database, space, key1, key2, "h", start_id, session) -> format, u16 server, modes
lock waiter:       ("sys", "l", database, space, key1, key2, "w", class, ticket)   -> format, u16 server, start_id, session, mode
lock wait:         ("sys", "w", start_id, session)                                 -> format, database, space, key1, key2, class, ticket
system metadata:   ("sys", ...)                                                    -> cluster-wide metadata
```

What the special keys are for: [schema and name keys](catalog.md#which-transactions-a-schema-change-aborts), [reference and children keys](transactions.md#foreign-keys), [sequences](transactions.md#sequences), [markers](transactions.md#unknown-commits), the [renewal key](transactions.md#renewing-the-snapshot), the [format version](#changing-a-stored-format), [schema jobs](catalog.md#online-schema-changes), [servers and their mailboxes](foundationdb.md#cancel-requests), temporary tables, whose rows, index entries and owner key lie in one range per session and are cleared when the session ends or its server's record is erased, and [advisory locks](transactions.md#advisory-locks), whose entries belong to `sys` because one database can be restored alone ([ADR-0069](decisions/0069-one-database-can-be-restored.md)) and must not bring back the locks of sessions that are gone.

**One database can be copied alone.** Everything that belongs to a database lies under its prefix, its OID is never used again, and no value under the prefix contains it. A test copies one prefix to another and compares the answers.

## Key and row encoding

Records: [ADR-0012](decisions/0012-key-encoding.md), [ADR-0013](decisions/0013-row-encoding.md), [ADR-0058](decisions/0058-room-in-the-stored-format.md), [ADR-0067](decisions/0067-rows-hold-every-column.md)

* **Keys:** A dedicated order-preserving key codec guarantees `encode(a) < encode(b)` bytewise if and only if `a < b` in SQL, supporting `ASC`/`DESC` and `NULLS FIRST`/`NULLS LAST` (including arbitrary-precision `numeric`).
* **Rows:** A separate versioned row codec is addressed by column attribute number (`attnum`), so `ADD COLUMN` / `DROP COLUMN` require no table rewrite unless they [change the primary key](#key-layout). Large rows are split over several chunks transparently. The first chunk says how many there are. A reader that finds more or fewer reports damaged data. Deleting or shrinking a row clears each chunk by its own key, because clearing a range costs FoundationDB's RocksDB engine more. Ranges are cleared only for many rows at once, as in `TRUNCATE` and `DROP`.
* **A row holds every column, also those of its primary key.** Keys give order and identity. Equal values have equal key bytes even if they look different, so a key cannot always give back what was stored.
* **Faithful types.** A scan may take a column's value from a key only for these: `bool`, `int2`, `int4`, `int8`, `oid`, `text`, `varchar`, `name`, `bytea`, `uuid`, `date`, `time`, `timetz`, `timestamp`, `timestamptz`, and `numeric(p,s)` and `char(n)`, whose form follows from the column's definition. Not faithful are `numeric` without a scale, `float4`, `float8`, `interval`, `json`, `jsonb`, arrays, and later text with a collation that treats different strings as equal. One function decides this, and a new type is not faithful until a test shows that it is.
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

An `INCLUDE` column is stored as computed, without compression, and counts toward the 90,000-byte limit of its index entry.

## The bytes

All numbers are big-endian, and all bytes are written in hexadecimal. `u16`, `u32` and `u64` are unsigned numbers of that many bits. A *varint* holds seven bits per byte, the lowest first, and every byte but the last has its highest bit set (LEB128). It is always as short as possible and has at most five bytes.

A reader refuses everything that a writer would not have written: a length that does not fit, bytes that are left over, a number with needless zeros. It reports damaged data and never guesses.

### The stored form of a value

This is how a value lies in a row. It keeps what was stored, also where SQL sees no difference: `1.0` and `1.00`, `-0` and `0`, `24:00:00` and `1 day`. For every type but [`jsonb`](#the-stored-form-of-jsonb) it is the binary format in which PostgreSQL sends the type.

| Kind | PostgreSQL's types | Stored form |
|---|---|---|
| Bool | `bool` | `00` or `01` |
| Int2, Int4, Int8 | `int2`, `int4`, `int8` | 2, 4 or 8 bytes, two's complement |
| Oid | `oid` and the `reg*` types | `u32` |
| Float4, Float8 | `float4`, `float8` | The 4 or 8 bytes of IEEE 754 |
| Numeric | `numeric` | `u16` number of digits, `i16` weight, `u16` sign, `u16` display scale, then each digit as `u16`. A digit is 0 to 9999, and the first one counts 10000 to the power of the weight. Sign: `0000` positive, `4000` negative, `c000` `NaN`, `d000` infinity, `f000` minus infinity. The first and the last digit are never 0. Zero has no digits, weight 0 and sign `0000`. `NaN` is `0000 0000 c000 0000`, and the infinities have the scale `0020` |
| Text | `text`, `varchar`, `name`, `"char"`, `pg_node_tree` | The bytes of the text, in UTF-8. `"char"` is always one byte |
| Char | `char(n)` | The same, with its padding |
| Bytea | `bytea` | The bytes |
| Date | `date` | `i32`, days since 2000-01-01. The largest and the smallest number are the infinities |
| Time | `time` | `i64`, microseconds since midnight, 0 to 86,400,000,000 |
| TimeTz | `timetz` | `i64` microseconds since midnight as for `time`, then the zone as `i32`: how many seconds it lies west of Greenwich |
| Timestamp | `timestamp`, `timestamptz` | `i64`, microseconds since 2000-01-01. The largest and the smallest number are the infinities |
| Interval | `interval` | `i64` microseconds, `i32` days, `i32` months |
| Uuid | `uuid` | 16 bytes |
| Json | `json` | The text as it was written, in UTF-8. It is never empty |
| Jsonb | `jsonb` | [A format byte and a tree](#the-stored-form-of-jsonb) |
| Point | `point` | The 8 bytes of IEEE 754 for `x`, then the 8 bytes for `y` |
| Path | `path` | `01` if closed and `00` if open, then the `u32` number of points, then 16 bytes for each point as for `point` |
| Array | The arrays in catalog tables | `u32` number of dimensions, 0 to 6, `u32` 1 if an element is `NULL` and otherwise 0, `u32` OID of the element type, then for each dimension its length and its lower bound as `i32`, then the elements, the last dimension changing fastest. An element is the `u32` length of its stored form and the stored form, or `ffffffff` for `NULL`. An empty array has no dimensions. `int2vector` and `oidvector` look the same, but their lower bound is 0, and an empty one has one dimension of length 0 |

### The stored form of `jsonb`

`01`, which is the format, and then one *node*, which is the whole value. The first byte of a node says what it is:

| Byte | Node | What follows |
|---|---|---|
| `00` | `null` | Nothing |
| `01` | `false` | Nothing |
| `02` | `true` | Nothing |
| `03` | A number | The stored form of the `numeric`, which is never `NaN` or an infinity |
| `04` | A string | Varint length in bytes, then the characters in UTF-8, without quotes and escapes |
| `05` | An array | `u32` number of elements, `u32` size of all elements in bytes, then the elements in their order, each a node |
| `06` | An object | `u32` number of members, `u32` size of all members in bytes, then the members. A member is the varint length of its key in bytes, the key in UTF-8, and a node |

For example, `{"b": 1.50, "a": [true]}` is

```
01 | 06 00000002 0000001b | 01 61  05 00000001 00000001 02 | 01 62  03 0002 0000 0000 0002 0001 1388
```

* **Keys are sorted by their length in bytes, then by their bytes,** and no key comes twice. This is PostgreSQL's order, which its text form shows. Of several members with the same key, the last one was kept.
* **A number keeps its scale,** so `1.50` stays `1.50`. Two values can therefore be equal in SQL and have different bytes. Equality, order and hashing must look at the nodes and never at the bytes.
* **There is no table of offsets.** Tenax always reads a whole value, and the sizes let a reader step over a node without looking into it.
* **Why it is not PostgreSQL's binary format,** which is a version byte and the text: every operator would have to parse the text again, and damage would show only then. The two cannot be mistaken for each other, because the byte after `01` is at most `06` here, and at least `09` in a text.
* **The format does not limit the nesting.** Reading a text does. Whoever walks a value must not use the call stack for its levels.
* **Damaged** are an unknown format or first byte of a node, a number or length that is not in its shortest form, a count or size that does not fit its nodes, a key that is not larger than the one before it, `NaN` or an infinity, and bytes that are left over. Reading a row checks only what costs the same for every size: the format, the first byte, that count and size are possible and that the node ends with the value. A number or string alone is checked whole. Everything else is checked by whoever walks the value, so each step can fail. As for `text`, no reader checks that the characters are UTF-8.

### A column in a key

First comes one byte, the *mark*. It is never inverted:

| Mark | Meaning |
|---|---|
| `00` | `NULL`, in a column with `NULLS FIRST` |
| `01` | A value follows |
| `02` | `NULL`, in a column with `NULLS LAST` |

After `01` comes the value. In a `DESC` column every byte of it is inverted (exclusive or with `ff`).

| Kind | Bytes of the value |
|---|---|
| Bool, Oid, Uuid | The stored form |
| Int2, Int4, Int8, Date, Time, Timestamp | The stored form with the highest bit flipped |
| Float4, Float8 | `-0` becomes `0`, and every `NaN` becomes `7fc00000` or `7ff8000000000000`. Then all bits of a negative number are flipped, and of any other only the highest |
| Text, Bytea | Each byte `00` becomes `00 ff`. At the end comes `00 01` |
| Char | The spaces at the end are cut off, then as for text |
| Numeric | One byte for the class: `01` minus infinity, `02` negative, `03` zero, `04` positive, `05` infinity, `06` `NaN`. Only `02` and `04` have more: the weight as `i16` with the highest bit flipped, then each digit as a `u16` that is twice the digit, plus 1 if another digit follows. For `02`, all bytes after the class are inverted |
| TimeTz | The time in Greenwich, which is the stored time plus the seconds west, as `i64` microseconds, then the seconds west as `i32`, both with the highest bit flipped |
| Interval | The whole length, with 30 days to a month and 24 hours to a day, as two numbers: the days as `i64` with the highest bit flipped, and the microseconds that are left as `u64`, which are 0 to 86,399,999,999. The days are rounded down, so `-1` microsecond is day -1 and 86,399,999,999 |

Why this works:

* The bytes of a value never begin with those of another value of the same kind: they have a fixed length, end with `00 01`, which appears nowhere else, or end with the first even `u16`.
* A digit that is followed by another is larger than the same digit at the end, so 1 sorts before 1.0001.
* Text sorts by its bytes, which is the collation `C`. A sort key of another collation is a string of bytes too, and will take the place of the text.

### Whole keys

A key begins with `01` and the OID of the database, or with the name `sys`. A name is written in ASCII and ends with `00`. The other parts have a fixed length, unless the table says otherwise.

| Key | Bytes |
|---|---|
| Everything of a database | `01`, `u32` database |
| Row | database, `"t"`, `u32` table, `u32` 1, the key columns |
| Later piece of a row | The key of the row, `01`, `u16` number of the piece. The first piece has the key of the row alone, the second has the number 1 |
| Entry of an ordinary index | database, `"t"`, `u32` table, `u32` index, the index columns, the key columns of the row |
| Entry of a unique index | database, `"t"`, `u32` table, `u32` index, the index columns, and the key columns of the row if one of the index columns is `NULL` and NULLs are distinct |
| Row of a catalog table | database, `"c"`, `u32` table, the key columns |
| Entry of a catalog index | database, `"c"`, `u32` index, the index columns, the key columns of the row |
| Entry of the reference index of `pg_depend` | database, `"c"`, `u32` 2674, `refclassid`, `refobjid`, `refobjsubid`, `classid`, `objid`, `objsubid`, `deptype` |
| Schema key | database, `"v"`, `"o"`, `u32` object |
| Name key | database, `"v"`, `"n"`, `u32` namespace, `u8` kind, the name as text in a key without a mark. Kind 1 is a schema, whose namespace is 0. Kind 2 is a relation: a table, an index or a view |
| Reference key | database, `"r"`, `u32` table, `u32` index, the index columns |
| Children key | database, `"k"`, `u32` constraint, the referenced columns as the parent's index encodes them |
| Sequence | database, `"s"`, `u32` sequence |
| Transaction marker | `"sys"`, `"m"`, `u8` shard, `u64` epoch bucket, 16 bytes of transaction ID |
| Marker watermark | `"sys"`, `"m_gc_watermark"` |
| Renewal key | `"sys"`, `"renewal"` |
| Format version | `"sys"`, `"format"` |
| Row of a table of the cluster | `"sys"`, `"c"`, `u32` table, the key columns |
| Server | `"sys"`, `"n"`, `u16` server |
| Cancel mailbox | `"sys"`, `"x"`, `u16` server, and for a request the 10 bytes of the versionstamp |
| Lock owner | `"sys"`, `"l"`, `u32` database, `u8` space, `u32` key1, `u32` key2, `"h"`, 16 bytes of start, `u64` session |
| Lock waiter | `"sys"`, `"l"`, `u32` database, `u8` space, `u32` key1, `u32` key2, `"w"`, `u8` class, `u64` ticket |
| Lock wait | `"sys"`, `"w"`, 16 bytes of start, `u64` session |
| Session key | `"sys"`, `"s"`, `u32` database, `u16` server |
| Temporary owner | `"sys"`, `"t"`, `u16` server, `u32` session |
| Temporary row | `"sys"`, `"t"`, `u16` server, `u32` session, `u32` table, `u32` 1, the key columns |
| Temporary sequence | `"sys"`, `"t"`, `u16` server, `u32` session, `u32` sequence, `u32` 0 |
| Entry of an index of a temporary table | `"sys"`, `"t"`, `u16` server, `u32` session, `u32` table, `u32` index, the index columns, and the key columns of the row under the unique rule |

* A table without a primary key has one key column, the hidden row ID, written like a `uuid`. All 128 bits are random.
* What follows the key of a row begins with a byte that says what it is. `01` is a piece number. All others are free.
* The size limit holds for a key without its piece number.

### A row

```
01 | u16 number of pieces | varint number of columns | the columns
```

The columns come in the order of their `attnum`, beginning with 1, and none is left out. `00` is `NULL`. Otherwise a varint gives the length of the stored form plus 1, and the stored form follows.

* **A column that was added later** has a larger `attnum` than the row has columns. The catalog knows its value.
* **A column that was dropped** is written as `NULL`. Older rows still hold a value, which a reader skips.
* **A row that is too large for one value** is cut into pieces as if it were one string of bytes. The first piece is cut where the limit is reached. Every later piece begins with a format byte `01` of its own, which counts towards the limit too. All pieces but the last are as large as the limit. The number of pieces includes the first one, so a row that is not cut has 1.

### The value of an index entry

An ordinary index without `INCLUDE` has empty values. All others:

```
unique:    01 | varint length | the key columns of the row, as in its key | columns
ordinary:  01 | columns
```

*Columns* are the `INCLUDE` columns, written like those of a row: their number, then each of them, in the order of the index's definition. Their number may be 0. The key of the row is the prefix of its table and the key columns from here, or for an ordinary index from the end of the entry's key.

### A layout

The catalog stores one for each table and each index.

```
table:  01 | 01 | varint number of parts | the parts
index:  01 | 02 | varint number of parts | the parts | u8 unique | varint number of INCLUDE columns | the INCLUDE columns
index with NULLS NOT DISTINCT: 01 | 03 | varint number of parts | the parts | u8 unique | varint number of INCLUDE columns | the INCLUDE columns
```

The first byte is the format, and the second the kind of layout: `01` a table, `02` an index, `03` an index with `NULLS NOT DISTINCT`. *Unique* is `01` for a unique index and `00` for any other. There is at least one part. The key of an index entry also holds the key columns of its table, but they stand only in the layout of the table. A layout of these kinds means that keys are built and columns encoded as described above, so another way to do either needs a new number here.

* **A part:** a source, a kind, and one byte of flags: 1 for `DESC`, plus 2 for `NULLS FIRST`.
* **An `INCLUDE` column:** `u16` `attnum`, and a kind.
* **A source:** `01` and the `u16` `attnum` of a column, `02` and the `u16` number of an expression of the index from 1, or `03` for the hidden row ID.
* **A kind:** one byte, then for some a detail:

| Byte | Kind | Byte | Kind |
|---|---|---|---|
| `01` | Bool | `0c` | Time |
| `02` | Int2 | `0d` | Timestamp |
| `03` | Int4 | `0e` | Interval |
| `04` | Int8 | `0f` | Uuid |
| `05` | Oid | `10` | Numeric, then `00`, or `01` and the display scale as `u16` |
| `06` | Float4 | `11` | TimeTz |
| `07` | Float8 | `12` | Json |
| `08` | Text | `13` | Jsonb |
| `09` | Char, then `00`, or `01` and the length as `u32` | `14` | Point |
| `0a` | Bytea | `15` | Path |
| `0b` | Date | | |

### The marker of a transaction and the watermark

The value of a marker is one byte: `01` if the transaction committed, `00` if it was [fenced](transactions.md#unknown-commits). The watermark is a `u64`, the last epoch bucket that was swept. An epoch bucket is a number of minutes since 1970.

### The format version of the cluster

The value is a `u32`. The only version so far is 1.

### Advisory lock entries

The value of an owner entry is the format byte, 1, then a `u16` server and one byte of modes: bit 0 shared, bit 1 exclusive. A byte that sets neither bit is damaged.

The value of a waiter entry is the format byte, 1, then a `u16` server, the 16 bytes of start, a `u64` session and one byte of mode: `00` shared, `01` exclusive.

The value of a wait key is the format byte, 1, then a `u32` database, a `u8` space, `u32` key1, `u32` key2, a `u8` class and a `u64` ticket.

### The catalog

A row of a catalog table is a row like any other. Its key columns are those of PostgreSQL's primary key, except:

* **`pg_depend`** is keyed by all of its seven columns, because PostgreSQL has no unique key there.
* **`pg_rewrite`** is keyed by `ev_class` and `rulename`, so that the rules of a relation lie together.
* **`pg_attrdef`** is keyed by `adrelid` and `adnum`, so that the defaults of a relation lie together. Its `adbin` holds the SQL text of the default.
* **`pg_constraint`** is keyed by `conrelid` and `conname`, so that the constraints of a relation lie together. A database made before primary keys and NOT NULL constraints had rows here keeps working without them, and no such row is added later.
* **`pg_description`** is keyed by `objoid`, `classoid` and `objsubid`; **`pg_shdescription`** by `objoid` and `classoid`. The latter belongs to the cluster and is shared by all databases.
* **`pg_inherits`** stores `inhseqno` as `int4`, as PostgreSQL does, in the row and in its key.

The catalog stores the reference index of `pg_depend`, which finds the dependents of an object, and three indexes of its own tables: `pg_class_relname_nsp_index` (2663) on `relname` and `relnamespace`, `pg_index_indrelid_index` (2678) on `indrelid`, and `pg_namespace_nspname_index` (2684) on `nspname`. Each is an ordinary index whose key ends with the key columns of its row. They are not marked unique, although PostgreSQL's 2663 and 2684 are, so that two rows may hold one name for a moment inside a transaction and no entry is lost. The entries of the reference index are rows with the same seven columns, the referenced side first.

Two tables belong to Tenax alone, and `pg_class` does not list them:

| Table | OID | Columns |
|---|---|---|
| `tenax_layout` | 9990 | `oid` of a table or index, which is the key, and its [layout](#a-layout) as `bytea` |
| `tenax_counter` | 9991, a table of the cluster | The number of the counter as `int4`, which is the key, and its next value as `int8`. Counter 1 gives out OIDs |

### Schema and name keys

The value of a schema key is the versionstamp of 10 bytes and the `u32` OID of the catalog table that describes the object: 1259 for a relation, 2615 for a schema. The value of a name key is the versionstamp alone. What a missing key means is in [catalog.md](catalog.md#the-catalog-and-its-cache).

## Changing a stored format

Record: [ADR-0048](decisions/0048-stored-format-versions.md)

During an upgrade, old and new servers share one database. If the new one writes something the old one misreads, data is lost.

* Everything Tenax stores has a versioned format: rows, keys, markers, sequences and schema jobs. A server that meets a version it does not know stops with an error and never guesses.
* The cluster has one format version, at `("sys", "format")`. Servers keep it with the cached catalog, and raising it bumps `\xff/metadataVersion`. Every write transaction adds a read-conflict range on it, so raising it also aborts writes of servers that have not noticed yet. Neither costs a read.
* What a server writes for itself, without a catalog, reads the format version with a conflict range in the same transaction: its record, mailboxes, and the removal of old markers. The same holds for the fence of an [unknown commit](transactions.md#unknown-commits). Once a cluster has been started, a missing format version is as bad as an unknown one. What a server does then is in [server.md](server.md#an-unknown-stored-format).
* A new server keeps writing the old format until every server is upgraded and the version is raised.
* The repository keeps example bytes of every format in `pkg/storage/layout/format_examples_tests.blood`, those of markers in `pkg/txn/commit/marker_tests.blood`, those of server records in `pkg/storage/keys/key_places_tests.blood`, those of cancel requests beside their code in `pkg/server/cluster/`, and tests read and write them. They were worked out from [the bytes](#the-bytes) and not from the code. The examples of an old version stay when a new one comes. This catches a change that alters writing and reading together, which a round-trip test cannot see.
* Until the first release, the owner may decide to throw old data away instead.

## Index families

Record: [B-tree indexes first](choices.md#b-tree-indexes-first)

* **Phase 1:** Ordered B-tree indexes (unique, composite, partial, expression, `INCLUDE` covering columns) mapped directly onto FDB's sorted keyspace.
* **Phase 3:** GIN inverted indexes for `JSONB`, arrays, and full-text search mapped onto FDB with the key [above](#key-layout), maintained transactionally alongside row writes and backfilled via [online schema changes](catalog.md#online-schema-changes). `category` says whether the entry is an ordinary element, a `NULL` element, an empty value or a `NULL` value, and only the first has an `extracted_key`. Without the last two, [some searches miss rows](https://github.com/postgres/postgres/blob/8aeee82acc8ace730fbc141bd33e2eeb2b258220/src/backend/access/gin/README).

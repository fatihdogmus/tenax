# Tenax v1.0 Architecture & Execution Plan: PostgreSQL-Compatible Distributed SQL on FoundationDB (Blood)

This specification is written to be handed directly to coding agents. It locks the architecture, database-internals design, distributed-systems invariants, and **DST-first / PBT-first verification discipline** for **Tenax**—a stateless, horizontally scalable, ACID-compliant, PostgreSQL-compatible SQL engine written in **Blood** on top of FoundationDB **8.0.1+ (API version 800)**.

Tenax is a serious open-source project built to production standards. It stays labelled **"not for production until Blood is"**: Blood is pre-alpha, its ownership checker has known gaps, and its cryptography and TLS are unaudited.

**Make it work, make it right, make it fast**, in that order. Phase 0 proves the stack works end to end. Phases 1–3 make it right. Speed is measured from Phase 1 on, but tuning targets are set only after Phase 1, from measured data. `docs/BENCHMARKS.md` defines the benchmarks, which follow the ones CockroachDB and YugabyteDB publish.

The plan covers the complete path to **v1.0** in a prototype phase and three delivery phases:

* **Phase 0 (Prototype):** A throwaway end-to-end slice (`psql` → parser → FoundationDB) that tests the riskiest Blood and FFI assumptions before anything is built on them.
* **Phase 1 (MVP):** Core OLTP SQL, Tier A PostgreSQL compatibility, thin `libfdb_c` (API 800) FFI client (`tenax-fdb-ffi`), Blood-native multi-node deterministic simulation (`Tasks.Deterministic`, `SimClock`, `SimNet`, `SimKvStore`, `std.Tape` shrinking), `pkg/verify` finite-state model checking, ubiquitous PBT across every subsystem, and real-cluster Jepsen-style partition, failover, and rebalancing verification. Zero dependency on Tier B features.
* **Phase 2 (Scale, Online DDL, Native FDB Wire Client & Full-Stack FDB Simulation):** F1-style online schema changes, horizontal write-hotspot mitigation, incremental catalog caching, a **pure-Blood FDB 8.0.x wire protocol client (`tenax-fdb-wire`, architecturally inspired by `libfdb_c` and `fdbgo` with binary RPC framing derived from FDB 8.0.x)**, and end-to-end deterministic simulation inside `fdbserver` 8.0's C++20 simulator.
* **Phase 3 (v1.0 — Near-100% Logical PostgreSQL Compatibility & Production Readiness):** Tier B SQL semantics (`PL/pgSQL`, triggers, window functions, arrays, `JSONB`, GIN indexes, ICU collations, declarative partitioning, complex views), cost-based planning, Phase 3 multi-node DST and metamorphic PBT gates, TLS, RBAC/RLS, Kubernetes deployment, and FDB 8.0 backup/restore (`fdbbackup`/`fdbrestore` + `range_digest` verification).

There are deliberately no time estimates anywhere in this plan. Do not add any.

---

## 0. Rules for the Agent

0. **Load the `blood` skill before touching any `.blood` file** (see `AGENTS.md`).
1. **DST and PBT are the default engineering methodology, not an afterthought.** This applies from Milestone 0 on. The Phase 0 prototype is exempt, and none of its code is carried over.
   * **PBT-first everywhere:** Never rely solely on hand-picked example tests when a general invariant can be stated. Every codec, type, operator, wire message, FDB RPC frame, binder rule, planner rewrite, executor operator, and state machine must have property-based tests driven by `std.Tape` with automatic shrinking to `bt1_` replay tokens.
   * **DST-first everywhere:** Every concurrent, stateful, multi-step, or distributed behavior—whether single-node session pipelining, background GC, multi-node SQL + FDB clusters, native FDB wire-client failover, online DDL, or `PL/pgSQL` exception handling—must be engineered to run deterministically under `Tasks.Deterministic` + `SimClock` + `SimNet` + `SimKvStore`, with *both* client workloads and fault schedules drawn from `std.Tape`.
2. **Decisions in Section 4 are locked.** Do not revisit them unless you hit a verified technical blocker. If blocked, document the blocker in `docs/decisions/` and escalate to the project owner.
3. **Real PostgreSQL is the oracle.** Whenever SQL, type, coercion, or error behavior is ambiguous, execute the statement against the pinned vanilla PostgreSQL 18 container and match its output, error message, detail/hint, and SQLSTATE exactly.
4. **Never modify expected test output.** Files imported from PostgreSQL's regression suite are frozen; CI must fail if any checksum changes.
5. **Never special-case a test.** No branching on test filenames, query text, suite table names, or expected literals. Fix the general engine behavior.
6. **Every bug fix adds a shrinking PBT or `bt1_` DST replay regression** that fails before the fix.
7. **Record non-obvious choices** as short ADRs in `docs/decisions/NNNN-title.md` (context, decision, consequences).
8. **Isolate `std.Unsafe` and FFI.** Only `tenax-parser-ffi`, `tenax-fdb-ffi` and, from Milestone 10, `tenax-fdb-sim` may declare `ffi: Ffi { .. }` in their `package.blood`. (`allow_ffi: true` is what a *dependent* sets on its `Dep` or `Grant` for one of these packages, which every package needs whose `main` or tests provide the C service; it appears nowhere else.) No program or other package may depend on `tenax-fdb-sim`. All other packages—including the Phase 2 pure-Blood FDB wire client (`tenax-fdb-wire`)—must be pure safe Blood with explicit `needs` capability sets so any module can be dropped into a DST or PBT harness without modifying production code.
9. **Verify dependency versions before pinning.** Record exact Blood toolchain, PostgreSQL, and FoundationDB pins in `docs/VERSIONS.md`. The Blood version is also pinned with `toolchain` in `workspace.blood` and upgraded weekly (Section 10).
10. **Zero AGPL code.** Do not copy code from AGPL projects (such as `pgfdb` or `pgrust`); reading them for design reference only is permitted. Porting from PostgreSQL's own source is allowed under the PostgreSQL License; retain the PostgreSQL copyright header in every ported file and in a top-level `NOTICE`. The same rule covers GPL and source-available extensions (Section 13): implement their documented behaviour, never copy their code.
11. **When Blood blocks you:** work around it (a small C shim inside an existing FFI package is acceptable), report it upstream with a minimal reproducer, and record it in `docs/decisions/`. Blood takes no outside pull requests, and we do not maintain a fork. If there is no workaround, stop and escalate to the owner.

---

## 1. Vision, Phased Definition of Done, and Scope Boundaries

### Goal

A stateless, masterless SQL server tier in Blood (`tenax`) speaking the PostgreSQL wire protocol over FoundationDB 8.0.1+. Applications connect as if to PostgreSQL. FDB provides consensus-backed replication, automatic failover, automatic sharding, and online rebalancing; Tenax provides full relational SQL semantics, catalog management, query planning/execution, distributed metadata coherence, and PostgreSQL protocol/error fidelity.

### Phased Definition of Done

| Phase | Target | Concrete Verification Gate |
|---|---|---|
| **Phase 0 (Prototype)** | Prove the stack end to end (Milestone P) | `psql` creates a table, inserts and selects a row through Blood, `libpg_query` and a real FDB 8.0.1 cluster; the four risk questions in Milestone P have written answers. |
| **Phase 1 (MVP)** | Core OLTP SQL + Partition-Tolerant Distributed Core (Milestones 0–7) | 1. **Automatic failover & partition tolerance:** Multi-node Blood DST (`Tasks.Deterministic` + `SimClock` + `SimNet` + `SimKvStore` + `std.Tape` fault shrinking) passes strict-serializability history checks across asymmetric partitions, blackholes, clock skew, and `commit_unknown_result`; `pkg/verify` proves session and marker-vs-GC state machines; real-cluster Jepsen-style fault suite survives coordinator/storage/log/SQL-node kills and network splits with zero lost acknowledged commits and zero duplicate writes.<br>2. **Zero manual shard keys:** Unmodified schemas load without distribution clauses and spread across ≥3 FDB storage servers.<br>3. **Online rebalancing:** Adding/excluding FDB storage processes under active load moves data automatically with nothing worse than retryable errors.<br>4. **Tier A Postgres compatibility:** 100% of Tier A passes serially and in parallel (order-aware mode) with frozen expected files and an empty or owner-approved ledger; full-suite scoreboard tracked on every commit.<br>5. **Ubiquitous PBT:** Codec order/round-trip, algebraic hash/equality coherence, wire text-vs-binary, stateful `SimKvStore` ↔ FDB 8.0 conformance, metamorphic planner equivalence, and shrunk differential SQL fuzzing all pass in CI. |
| **Phase 2 (Scale, Native FDB Client & Full-Stack DST)** | Online DDL, Write-Hotspot Scaling, Pure-Blood FDB 8.0 Wire Client & `fdbserver` Simulation (Milestones 8–10) | 1. F1 online schema state machine (`pkg/verify` + multi-node DST) backfills indexes/constraints on live multi-GB tables under concurrent writes and partitions with zero corruption.<br>2. Hot-range detector + hash-salted indexes sustain horizontal write scaling on sequential-PK workloads.<br>3. Pure-Blood FDB 8.0 wire client (`tenax-fdb-wire`) passes RPC framing PBT, stateful differential conformance PBT against `tenax-fdb-ffi` (`libfdb_c` 8.0.1), `SimNet` TCP-level DST, and the full Milestone 4 real-cluster Jepsen partition suite.<br>4. Full-stack `fdbserver` 8.0 C++20 simulator bridge executes Tenax workloads directly under FDB's Buggify fault injector with zero invariant violations. |
| **Phase 3 (v1.0)** | Near-100% Logical Postgres Compatibility & Production Readiness (Milestones 11–14) | 1. **Tier A + Tier B pass gate:** 100% of logical PostgreSQL regression tests pass (order-aware mode), covering `PL/pgSQL`, triggers, window functions, arrays, `JSONB`, GIN indexes, ICU collations, declarative partitioning, views, and RBAC/RLS.<br>2. Cost-based planner + statistics active, verified by metamorphic planner PBT (`SeqScan ≡ IndexScan ≡ CostPlan`).<br>3. Phase 3 multi-node DST passes for GIN online backfill, `PL/pgSQL` `EXCEPTION` savepoint recovery under `40001`/`commit_unknown_result`, and `ATTACH`/`DETACH PARTITION`.<br>4. Production operations verified: TLS, roles/RBAC/RLS, Kubernetes deployment, FDB 8.0 backup/restore + `range_digest` verification, and v1.0 soak certification across Blood DST, `fdbserver` simulation, and real-cluster Jepsen chaos. |

### Explicit Non-Goals & Deferrals

* **Permanently excluded (Tier C — PostgreSQL physical storage internals):** Heap tuple identifiers (`ctid`), physical `VACUUM` page counts and visibility-map internals, tablespaces, replica identity, two-phase commit (`PREPARE TRANSACTION`), lock-wait isolation tests, and matching PostgreSQL `EXPLAIN` plan text.
* **Explicitly out of scope (Scope 3):** Rewriting `fdbserver` itself (consensus, TLogs, data distributor, on-disk storage engine) in Blood. Tenax builds on real FoundationDB 8.0.1+ storage clusters.
* **Explicit v1.0 transaction boundaries (addressed post-v1.0 via Section 12 blueprint):** Interactive read-write transactions exceeding FDB's ~5-second duration limit or 10 MB write cap, and lock-waiting `READ COMMITTED` / `SELECT ... FOR UPDATE` / `NOWAIT` / `SKIP LOCKED` semantics.
* **Deferred post-v1.0:** `GiST`, `SP-GiST`, and `BRIN` index families; `LISTEN/NOTIFY` (FDB watches or native CDC) and logical replication (native CDC, still experimental in FDB 8.0); built-in versions of 20 popular extensions (Section 13).
* **Not planned:** loading C extension modules, and very large extensions such as PostGIS, TimescaleDB and Citus.

---

## 2. System Model: What FoundationDB 8.0 Gives Us and What It Constrains

### CAP & Masterless Semantics

* **Strictly CP:** FoundationDB guarantees **strict serializability** (linearizability + serializability) and never allows split-brain. Under a network partition, the side holding coordinator/TLog quorum continues serving transactions; the minority side blocks or fails closed.
* **Stateless, masterless SQL tier:** Every `tenax` SQL node is identical and holds zero durable state. Clients connect to any SQL node behind any L4/TCP load balancer; losing a SQL node drops only its active client sockets.
* **Operationally masterless storage tier:** FDB has no static primary node. It dynamically elects internal stateless/stateful roles (Cluster Controller, Sequencer, Proxies, Resolvers, TLogs) and fails them over automatically in seconds.

### Guarantees & Hard Limits (FDB 8.0.1+ / API Version 800)

Verify exact numeric limits against the FoundationDB 8.0 "Known Limitations" documentation.

| Property / Limit | Value | Architectural Consequence for Tenax |
|---|---|---|
| Transaction duration | ~5 seconds | FDB retains ~5s of MVCC version history. Transactions open longer fail with `transaction_too_old`. Long bulk loads and index builds cannot run inside a single FDB transaction. |
| Transaction write size | 10 MB | One atomic transaction cannot exceed 10 MB of mutations. The limit is 10,000,000 bytes and also counts conflict-range keys. FDB recommends staying under 1 MB, so batch jobs target about 1 MB per transaction. Transactions reject >10 MB; only opted-in `COPY` (D6) and Phase 2 online DDL chunk across transactions. |
| Key size | 10 kB | Indexed key values have an enforced size ceiling. |
| Value size | 100 kB | Large rows are transparently chunked across adjacent KV entries. |
| Optimistic concurrency | Conflict detection at commit | FDB does not block on row locks; conflicting transactions abort at commit with `not_committed` → SQLSTATE `40001`. |
| No storage-layer compute | KV reads only | All filtering, projection, and aggregation happen in SQL nodes; pipelined concurrent batch reads are critical. |
| Unknown commit outcome | `commit_unknown_result`, `transaction_timed_out`, `cluster_version_changed` | Commit status is ambiguous after any of these. `libfdb_c` makes sure the original commit is no longer in flight only before returning `commit_unknown_result`; after the other two it **may still commit later**. Requires idempotency markers, an abort fence, and fail-closed GC (D7). |
| Automatic idempotency | "In development and not ready for general use" in 8.0.1 | Not used. Tenax keeps its own markers (D7). |
| FDB 8.0 upgrades leveraged | API 800, C++20 `fdbserver`, `range_digest`, Bulk Dump/Load, gRPC `ControlService` | Leaner `fdb_c.h` surface (deprecated multitenancy/metaclusters/blob granules removed), cleaner simulator builds without the legacy Flow transpiler, and partition-independent storage fingerprinting for Phase 3 backup verification. |

---

## 3. Architecture & Blood Workspace

```
      clients: psql, libpq, JDBC, psycopg, tokio-postgres, ORMs
                    |   PostgreSQL v3 wire protocol
           [ TCP Load Balancer ]
          /          |          \
     [tenax]      [tenax]      [tenax]     identical, stateless Blood SQL nodes
          \          |          /
     tenax-fdb-ffi (Ph.1) / tenax-fdb-wire (Ph.2) / SimKvStore (DST)
                     |
         [ FoundationDB 8.0 Cluster ]      replicated, auto-sharded, auto-rebalanced
```

### Life of a Statement

1. `tenax-wire` decodes the PostgreSQL v3 message and dispatches SQL to the session state machine.
2. `tenax-parser` invokes `tenax-parser-ffi` (`libpg_query`) and converts the result into pure Blood AST structs.
3. `tenax-txn` ensures an active `linear` transaction handle, snapshot-reads `\xff/metadataVersion`, and refreshes the node's catalog cache if stale.
4. `tenax-binder` resolves identifiers, types, overloads, and implicit casts against the catalog merged with any uncommitted transaction-local DDL overlay, and adds a read-conflict range on the schema key of every object and name it used (D8).
5. `tenax-planner` generates a physical plan (closed tagged enum tree pushing point lookups, index range scans, covering scans, and batched lookups where possible).
6. `tenax-executor` executes the plan inside a query-scoped `std.mem.Arena`: reads merge FDB snapshots with the transaction's local write buffer; writes land only in the local write buffer tagged with the current statement ID.
7. On `COMMIT`, `tenax-txn` consumes the `linear` transaction handle, writes the shard-prefixed transaction marker key, flushes buffered mutations to FDB, commits atomically, and forces compile-time consumption of any `linear` `CommitUnknownToken` if the commit outcome is ambiguous.
8. `tenax-wire` encodes rows (text or binary) or PostgreSQL-exact errors back to the client.

### Blood Workspace (`tenax`)

Only `tenax-parser-ffi`, `tenax-fdb-ffi` and `tenax-fdb-sim` may declare `ffi` in their manifest. Every other package is pure safe Blood with explicit `needs` capabilities.

| Package | FFI? | Responsibility |
|---|---|---|
| `tenax-parser-ffi` | Declares `ffi` | Minimal C FFI wrapper around `libpg_query` (PostgreSQL 18). |
| `tenax-fdb-ffi` | Declares `ffi` | Scope 1: Thin (~1k–2k LOC) C FFI wrapper around `libfdb_c` (FDB 8.0.1+, API version 800), bridging FDB future callbacks into Blood's structured task runtime. Kept permanently as a config fallback and differential oracle. |
| `tenax-fdb-sim` | Declares `ffi` | Phase 2 (Milestone 10): C shim and `KvStore`, clock and random layers that run Tenax inside FDB's own simulator. Built only as a shared library that `fdbserver` loads; nothing depends on it. |
| `tenax-fdb-wire` | Pure Blood | Scope 2 (Phase 2): Pure-Blood FDB 8.0.x wire protocol client (~8k–15k LOC) over `needs { Net, Clock, Tasks }`, architecturally inspired by `libfdb_c` and `fdbgo` with binary RPC framing derived from FDB 8.0.x. |
| `tenax-wire` | Pure Blood | Native PostgreSQL v3 wire protocol, SCRAM-SHA-256 & TLS auth, session state machine, portals, prepared statements. |
| `tenax-parser` | Pure Blood | Pure Blood AST definitions and conversion from `tenax-parser-ffi`. |
| `tenax-types` | Pure Blood | Datum representation, text/binary I/O, casts, comparisons, hashing, `numeric`, date/time, Phase 3 arrays/`jsonb`/ICU collations. |
| `tenax-builtins` | Pure Blood | Built-in functions, operators, aggregates, and window functions keyed by PostgreSQL OID. |
| `tenax-catalog` | Pure Blood | Catalog model, build-time `*.dat` bootstrap, `pg_catalog`/`information_schema` tables, `metadataVersion` cache, transaction-local DDL overlay, Phase 2 F1 schema state machine. |
| `tenax-binder` | Pure Blood | Name resolution, overload resolution, implicit coercion, view expansion, Phase 3 `PL/pgSQL` & trigger binding. |
| `tenax-planner` | Pure Blood | Logical rewrites, physical planning, Phase 2 salt-bucket merge planning, Phase 3 statistics & cost model. |
| `tenax-executor` | Pure Blood | Closed-enum pull-based Volcano operators over query-scoped `std.mem.Arena` batches, concurrent `scope`-fanned index lookups, Phase 3 `PL/pgSQL` VM & window/partition operators. |
| `tenax-storage` | Pure Blood | Swappable `KvStore` capability, `@budget`-gated order-preserving key codec, versioned row codec + chunking, write buffer, deterministic fault-injecting `SimKvStore`. |
| `tenax-txn` | Pure Blood | `linear` transaction handles, savepoints, `linear` `commit_unknown_result` marker + GC watermark resolution, automatic retry policy, FDB error mapping, epoch-fenced sequences. |
| `tenax-server` | Pure Blood | Server binary, root supervisor `scope`, CLI, config, metrics, locality/hot-range reporter, Phase 2 backfill worker & marker GC sweeper, Phase 3 backup/restore CLI. |
| `tenax-testkit` | Pure Blood | Regression runner, oracle differ, scoreboard, `std.Tape`-shrunk differential query fuzzer, Blood multi-node DST harness, `pkg/verify` specs, Jepsen-style real-cluster chaos harness, Phase 2 workloads for the `fdbserver` 8.0 simulator. |

---

## 4. Locked Architectural Decisions

### D1. Embed PostgreSQL's real parser (`libpg_query`)
Parse SQL via `tenax-parser-ffi` wrapping `libpg_query` (PostgreSQL 18). Accept the isolated C dependency to eliminate grammar drift, syntax-error mismatch, and parser maintenance. Link it as an archive built by its own Makefile, and convert its JSON tree by hand: every node lists the fields it accepts, so an unsupported clause is an error and never dropped silently. Do not use Blood's generated Protobuf decoder until it stops overflowing the stack on ordinary queries (`docs/decisions/0002-parser-linking.md`).

### D2. Drive semantics from PostgreSQL's catalog data
At build time, ingest `src/include/catalog/*.dat` from the pinned PostgreSQL 18 source (types, functions, operators, casts, aggregates, operator classes) to bootstrap `pg_catalog` and drive `tenax-binder`. Register Blood built-in implementations by PostgreSQL OID. Calling an unimplemented OID must raise a clear `FEATURE_NOT_SUPPORTED` (`0A000`) error naming the OID—never a silent wrong result.

### D3. Pin one PostgreSQL + FoundationDB version tuple everywhere
Pin **PostgreSQL 18.6**, the version whose grammar `libpg_query` 18.1.0 carries, across catalog `.dat` files, regression suite, `psql` client, oracle container, and reported `server_version`. Move to a newer 18.x only together with `libpg_query`. Stay on 18 through v1.0; PostgreSQL 19 is released, but `libpg_query` has no release for it yet. Pin **FoundationDB 8.0.1+ (API version 800)** across `tenax-fdb-ffi`, `tenax-fdb-wire`, Docker Compose clusters, and Phase 2 `fdbserver` simulation. Apple marks 8.0.0 and 8.0.1 as pre-releases (the newest release not marked so is 7.4.8), so take 8.0.x patch releases as they appear, and require an 8.0.x that is no longer a pre-release for v1.0 certification.

### D4. Key layout, random keyless row IDs, and Phase 2 write-sharding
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
sequence:          (db, "s", sequence_oid)                                         -> (next_block_start, seq_epoch)
txn marker:        ("sys", "m", shard_byte, epoch_bucket, txn_id)                  -> 0x01 committed | 0x00 fenced (never committed)
marker watermark:  ("sys", "m_gc_watermark")                                       -> u64 epoch_bucket
schema job (Ph.2): ("sys", "ddl", job_id)                                          -> backfill checkpoint state
system metadata:   ("sys", ...)                                                    -> cluster-wide metadata
```

### D5. Order-preserving key codec & versioned row codec (`@budget`-gated)
Build a dedicated order-preserving key codec guaranteeing `encode(a) < encode(b)` bytewise if and only if `a < b` in SQL, supporting `ASC`/`DESC` and `NULLS FIRST`/`NULLS LAST` (including arbitrary-precision `numeric`). Build a separate versioned row codec addressed by column attribute number (`attnum`) so `ADD COLUMN` / `DROP COLUMN` require no table rewrite, plus transparent multi-chunk encoding for rows exceeding FDB's 100 kB value limit. Enforce `@budget(max_heap_allocs: 0, max_buffer_copies: 0)` on hot encode/decode routines so coding agents cannot introduce hidden allocations.

### D6. Strictly 1:1 FDB transactions through v1.0, with ACID-safe bulk boundaries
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
* Keep `tenax-txn` and `tenax-storage` capability interfaces cleanly decoupled from raw FDB handles so the post-v1.0 Percolator MVCC/write-intent slow path (Section 12) can drop in without altering the binder, planner, or executor.

### D7. Write buffer, `linear` commit tokens, shard-prefixed markers & fail-closed GC watermark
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

### D8. Transactional FDB catalog with per-object schema fencing
Store all catalog tables in FDB. `\xff/metadataVersion` tells a node *whether its cache is fresh*; per-object schema keys decide *which transactions a DDL aborts*. A conflict range on the single global key would abort every running write transaction on every DDL anywhere in the cluster, which PostgreSQL's parallel regression schedule would trigger constantly.
* Every SQL transaction **snapshot-reads `\xff/metadataVersion`** at startup (no conflict range). FDB returns it with the read version, so this adds no storage read, and it proves whether the cached catalog is current at that read version.
* The binder records every object a statement used and every name it looked up, **including names that were not found**. `tenax-txn` adds read-conflict ranges on the matching schema and name keys (D4). It does not need to read those keys.
* Every DDL transaction writes the schema and name keys of everything it creates, changes or drops, and bumps `\xff/metadataVersion`, all with atomic versionstamp mutations in the same FDB transaction as its catalog mutations. If it commits first, exactly the write transactions that depended on those objects or names abort with `40001`, and none can write stale-schema rows.
* Dependencies count as uses: a statement on a table also depends on that table's indexes, constraints, and any views, types or functions it was bound through.
* Temporary objects live in the session's own overlay and never bump `\xff/metadataVersion`.
* Maintain a **transaction-local catalog overlay** layered over the node's cached snapshot so uncommitted DDL (`BEGIN; CREATE TABLE t...; INSERT INTO t...; ROLLBACK;`) is visible only inside its own transaction and disappears cleanly on rollback or savepoint abort.
* Cached prepared statements and query plans record the `metadataVersion` under which they were bound and re-bind automatically whenever `metadataVersion` advances.
* Phase 1 reloads the full catalog snapshot on version change; Phase 2 upgrades to per-object incremental cache invalidation.

### D9. Block-cached sequences with epoch-fenced admin operations
* `nextval()` draws from a node-local pre-allocated range (e.g., 1,000 values) reserved via a short, separate FDB transaction so concurrent inserts never contend on a single counter key.
* `setval()`, `ALTER SEQUENCE` and `DROP SEQUENCE` atomically increment the sequence's `seq_epoch`. `setval()` does **not** touch `\xff/metadataVersion` or any schema key, so it aborts no other transaction. `ALTER`/`DROP SEQUENCE` are DDL and also follow D8.
* The first `nextval()` on a sequence in each transaction snapshot-reads the sequence key. If the epoch has advanced, the node discards its cached block before serving a value. Every transaction that starts after a `setval`/`RESTART` commits therefore sees it, on every SQL node, at the cost of one small read that can run in parallel with the statement's other reads.

### D10. Closed-enum pull-based executor & phased planner
Write a pull-based Volcano executor using closed tagged enums (`enum Executor { SeqScan(...), IndexScan(...), HashJoin(...), ... }`)—respecting Blood's second-class closure rules while avoiding dynamic dispatch overhead—with query-scoped `std.mem.Arena` row batches so zero-copy slices stay clean without lifetime cascades. Pipeline and batch FDB point/range lookups concurrently via Blood structured concurrency (`scope`/`all`). Start with a rule-based planner in Phase 1; add table statistics (`ANALYZE` writing histograms/MCVs into FDB catalog stats tables) and cost-based join/access planning in Phase 3.

### D11. Collations: `C`/`POSIX` in Phase 1, ICU sort keys in Phase 3
Phase 1 supports `C`/`POSIX` byte-order collation only. Phase 3 adds full ICU collation support by encoding ICU collation sort keys into the order-preserving key codec (D5) for indexed text columns and using ICU comparison in sort/comparison operators.

### D12. Ubiquitous Blood-native DST, `pkg/verify` Model Checking & `std.Tape` PBT
DST and PBT are architectural primitives across the entire workspace, not optional test suites:
* **Capability-based determinism:** All storage (`KvStore`), networking (`Net`), wall clock (`Clock`), RNG (`Rng`), and concurrency (`Tasks`) are Blood `needs` capabilities swapped statically with `provide`.
* **Unified `std.Tape` shrinking:** Both randomized client workloads and simulated fault schedules (partitions, packet drops, blackholes, clock jumps, kills) draw from `std.Tape`. Every DST or PBT failure shrinks automatically to a minimal reproducer with a deterministic `bt1_` replay token committed to CI.
* **Where it runs:** In Blood 0.0.22, `Tasks.Deterministic` interleaves tasks only in the interpreter (`blood test --engine vm`); natively, its forks run inline. Multi-node DST therefore runs interpreted. Milestone P measured about 1,000 minimal transactions per second per process, and about 12,000 with 16 processes on 32 CPUs (`docs/decisions/0003-simulation-speed.md`). Real transactions cost more, so measure again in Milestone 2 and size seed budgets from that.
* **Limits of the interpreter:** One seed may build at most 64 MiB of memory in total, freed memory included, which was about 2,400 minimal transactions. Prefer many short seeds to a few long ones. A test over the limit is *refused* (exit status 2), not failed: CI must treat that as a failure. The interpreter cannot call C, so simulated workloads start from ASTs or pre-parsed trees, never from SQL text.
* **Native tests:** Anything that calls C, such as the FDB conformance PBT, runs natively and shrinks through `pkg/verify`'s in-process driver.
* **Built-in finite-state model checking (`pkg/verify`):** Exhaustively verify protocol state machines (wire sessions, D7 marker-vs-GC protocol, D9 sequence epochs, D15 F1 online DDL) directly against the real Blood implementation.
* **Stateful `SimKvStore` ↔ FDB 8.0 conformance PBT:** Continuously prove `SimKvStore` matches real FDB 8.0.1+ by firing identical `std.Tape`-generated random sequences of reads, range scans, writes, clears, conflict ranges, and concurrent commits against both backends.
* **Full-stack `fdbserver` 8.0 simulation (Phase 2):** Load Tenax workloads as a shared library into the unmodified, released `fdbserver` 8.0 and run them under its Buggify simulator for end-to-end storage + SQL fault verification. FoundationDB is never built from source for this (`docs/decisions/0004-fdbserver-simulator-bridge.md`).

### D13. Exact PostgreSQL error fidelity
Centralize all error constructors in `tenax-types`/`tenax-wire`, copying exact message templates, `DETAIL`, `HINT`, cursor positions, and 5-character SQLSTATE codes from the pinned PostgreSQL 18 source. `libpg_query` returns only the message and cursor position of a parse error; it drops the SQLSTATE, `DETAIL`, `HINT` and notices. `tenax-parser-ffi` must recover them with a small patch or C code that calls the parser's internals.

### D14. Dual regression comparison modes
`tenax-testkit` evaluates every PostgreSQL regression file in two modes and reports both on the scoreboard:
* **strict:** Byte-for-byte identical to frozen PostgreSQL expected output.
* **order-aware:** Identical except queries lacking a top-level `ORDER BY` compare result rows as an unordered multiset.

Milestone gates use **order-aware** mode; every non-order discrepancy must either be fixed or logged in the owner-approved ledger (Section 8).

### D15. Online DDL via F1 / Record-Layer Schema State Machine (Phase 2)
Inline DDL handles small tables fitting within FDB's 10 MB mutation limit in Phase 1. For arbitrary-size tables in Phase 2, schema changes that backfill indexes or validate constraints execute through an explicit four-state online schema machine coordinated via the table's schema key (D8):

`ABSENT` → `DELETE_ONLY` → `WRITE_ONLY` → `PUBLIC`

Every state transition writes the table's schema key and bumps `\xff/metadataVersion`, so a write transaction bound to an earlier state cannot commit after it. The coordinator also waits for a drain window exceeding FDB's 5-second transaction lifetime before the next transition, as a second line of defence. (With schema-key fencing, `DELETE_ONLY` and the drain wait may be redundant. Remove them only if `pkg/verify` proves it, and record the result as an ADR.) Resumable backfill workers scan the primary-key range in bounded FDB transactions (e.g., 1,000 rows / 1 MB per txn) writing idempotent index entries while live `WRITE_ONLY` nodes maintain new mutations concurrently.

### D16. Index families: B-tree (Phase 1) + GIN inverted indexes (Phase 3)
* **Phase 1:** Ordered B-tree indexes (unique, composite, partial, expression, `INCLUDE` covering columns) mapped directly onto FDB's sorted keyspace.
* **Phase 3:** GIN inverted indexes for `JSONB`, arrays, and full-text search mapped onto FDB as `(db, "t", table_oid, idx_id, extracted_key, pk_cols)`, maintained transactionally alongside row writes and backfilled via D15.

### D17. Security, multi-database tenancy, licensing & deployment
* **Multi-database tenancy:** One FDB cluster hosts multiple logical SQL databases separated by database OID prefix (`CREATE DATABASE` / `DROP DATABASE` via range clear).
* **Security:** Phase 1 ships SCRAM-SHA-256 and trust auth without TLS; Phase 3 adds TLS, roles/privileges (`GRANT`/`REVOKE`), and row-level security (RLS).
* **TLS and cryptography:** Use Blood's own `pkg/tls` (server side, TLS 1.3 only) and `std.crypto`, behind a service interface so an audited library can replace them. Both are unaudited; say so in the README, the documentation, and a startup log line when TLS is on.
* **FDB is not a security boundary:** anyone who can reach the FDB cluster can read and write every database. Deployment guides must keep it on a private network.
* **Platforms:** Linux x86-64 and arm64. macOS may work for development but is not supported.
* **Deployment:** Phase 1 targets Docker Compose; Phase 3 adds Kubernetes deployment manifests/operator integration and FDB 8.0 backup/restore tooling.
* **License:** `Apache-2.0` with top-level `NOTICE` for any PostgreSQL-derived code/data.

### D18. Two-Stage FoundationDB Client Strategy (Scope 1 → Scope 2; Scope 3 Excluded)
* **Phase 1 — Scope 1 (`tenax-fdb-ffi`):** Thin (~1k–2k LOC) FFI wrapper around `libfdb_c` (FDB 8.0.1+, API version 800) so Phase 1 ships rapidly on Apple's battle-tested client. A small C callback writes an `eventfd` per open transaction, and the task waits on it through `std.sys.Poll`.
* **Never one waiting task per client, read or lock.** In Blood 0.0.22 every waiting task holds an operating system thread, and a process stops at 512 of them on 32 CPUs (256 on small machines); past that, all other tasks stop too (`docs/decisions/0001-fdb-callbacks.md`). So one task starts many reads and then waits for them, a few tasks watch all idle client connections, and the number of open transactions has a hard limit.
* **Phase 2 — Scope 2 (`tenax-fdb-wire`):** Pure-Blood FDB 8.0.x wire protocol client (~8k–15k LOC) built over `needs { Net, Clock, Tasks }`, eliminating `libfdb_c` C++ callback threads and unlocking TCP-level `SimNet` DST. Because `fdbgo` targets the older FDB 7.3 protocol, use `fdbgo` and `libfdb_c` for high-level client architecture (coordinator discovery, cluster-file parsing, location caching, GRV/commit proxy routing, retry loops), while deriving exact binary RPC framing from FDB 8.0.x source and verifying it continuously via differential PBT against `tenax-fdb-ffi`.
* **Permanent oracle & fallback:** Retain `tenax-fdb-ffi` permanently behind a runtime configuration flag and as the differential test oracle for `tenax-fdb-wire`. `tenax-fdb-ffi` stays the default until every Milestone 10 gate passes; switching the default is an owner decision.
* **Explicitly excluded (Scope 3):** Rewriting `fdbserver` itself in Blood is out of scope.

---

## 5. Phase 0 — Prototype, and Phase 1 — MVP Milestones (Milestones 0–7)

### Milestone P: End-to-End Prototype (throwaway)

Build the smallest thing that answers the riskiest questions, before Milestone 0. It lives in `prototype/`, is exempt from rule 1, and is deleted when Milestone 0 starts. Only what it taught us is kept.

Scope: `psql` connects without a password, then runs `CREATE TABLE` with an integer primary key and a text column, `INSERT` of one row, and `SELECT` of that row by key, against a real FDB 8.0.1 cluster in Docker.

Questions it must answer in `docs/decisions/`:
1. **FDB callbacks:** `libfdb_c` completes futures by calling back on its own network thread. Can Blood's task runtime wait on them safely and efficiently? If a callback from a foreign thread is unsafe, compare a small C shim (a completion queue plus an `eventfd`) with blocking waits.
2. **Parser linking:** Can `libpg_query` 18.1.0 be built and linked through a Blood package, and can its parse tree be converted without unsafe code outside the FFI package?
3. **Simulation speed:** How many simulated transactions per second does the interpreter manage with 3 SQL nodes and a minimal `SimKvStore`? This sets every DST seed budget.
4. **`fdbserver` simulator bridge (paper study plus a minimal build):** Can Blood code compiled as a static library run inside FDB's single-threaded simulator at all? This decides how Milestone 10 is built.

Answers: all four are yes, with limits. They are in `docs/decisions/0001` to `0004`, and Sections 3 to 12 already take them into account. The code is in the Git history at commit `2c4d284`.

**Exit criteria:**
* [x] The `psql` session above works against real FDB, including after restarting the SQL node.
* [x] All four questions are answered with evidence. Any blocker without a workaround has gone to the owner.
* [x] The owner has approved starting Milestone 0.

Phase 1 delivers a rock-solid, partition-tested, horizontally scalable OLTP SQL engine passing 100% of Tier A PostgreSQL tests. **Nothing in Phase 1 depends on Tier B features**, except any minimal prerequisites explicitly surfaced by the Milestone 0 audit.

### Milestone 0: Workspace, Oracle Harness & Dependency Audit

Build the measurement harness and uncover hidden test-suite prerequisites before writing engine code.

* Initialize the `tenax` Blood workspace (Section 3), formatting/lint checks, and CI pipelines (Section 10).
* Audit the SQL that Gitea and Keycloak run (from their source and a statement log against vanilla PostgreSQL 18) and confirm they need no Tier B feature. If one does, propose a replacement to the owner before Milestone 7 depends on it.
* Stand up Docker Compose: multi-process FDB 8.0.1+ cluster, vanilla PostgreSQL 18 oracle container, and `tenax-server` slot.
* Vendor PostgreSQL 18's `src/test/regress` (`sql/`, `expected/`, `data/`, `parallel_schedule`) into `third_party/postgres-regress/` with a CI-enforced SHA-256 checksum manifest.
* Build the `tenax-testkit` regression runner (invoking pinned `psql`, diffing in strict and order-aware modes, emitting a per-file/per-statement scoreboard artifact).
* **Mandatory Dependency Audit:** Parse `test_setup.sql` and every Tier A test file to catalog every hidden syntax or feature dependency (such as `TEMP` tables, no-op `VACUUM`/`ANALYZE`, `CREATE FUNCTION` C helpers, or minimal array/inheritance constructs) and record the exact Tier A/B/C split in `testkit/tiers.toml`.

**Exit criteria:**
* [ ] Regression runner reports 100% pass rate against the vanilla PostgreSQL 18 oracle.
* [ ] CI fails immediately if any file under `third_party/postgres-regress/` is modified.
* [ ] `testkit/tiers.toml` and `docs/audit/tier-a-dependencies.md` are committed and owner-approved.
* [ ] Scoreboard artifact publishes on every commit.

### Milestone 1: Wire Protocol, Sessions, Wire PBT & `pkg/verify`

* Implement PostgreSQL v3 wire protocol natively in `tenax-wire`: startup, parameter status, trust & SCRAM-SHA-256 auth, simple query, extended query (`Parse`, `Bind`, `Describe`, `Execute`, `Sync`), cancel requests.
* Watch idle connections from a few tasks with `std.sys.Poll`, and give a connection a task of its own only while it runs a statement (D18).
* Implement the PostgreSQL session transaction state machine (`Idle`, `InTransaction`, `FailedTransaction`).
* Implement the GUC settings registry (`SET`/`SHOW`/`RESET`), accepting unknown planner/storage GUCs from the regression suite as stored no-ops.
* Support constant evaluation: `SELECT 1`, `SELECT version()`, `SHOW server_version`.
* Build `pkg/verify` exhaustive state-space checks for the session state machine and `std.Tape`-driven PBT for wire message framing, arbitrary TCP chunk fragmentation, pipelining, and cancel races.

**Exit criteria:**
* [ ] `psql`, `libpq`, JDBC, `psycopg`, and `tokio-postgres` connect and execute simple and extended queries.
* [ ] With 5,000 idle connections open, new clients still connect and get answers.
* [ ] `pkg/verify` proves the session state machine has zero invalid transitions or deadlocks.
* [ ] `std.Tape` wire-framing & fragmentation PBT passes with shrinking to `bt1_` replay tokens verified.

### Milestone 2: Storage Foundation, Catalog Bootstrap & Multi-Node Blood DST Core

* Implement the `KvStore` capability, `tenax-fdb-ffi` (FDB 8.0.1+, API version 800), and deterministic fault-injecting `SimKvStore` enforcing exact FDB limits (5s lifetime, 10 MB write size, 10 kB key, 100 kB value) plus injectable conflicts, timeouts, ambiguous commits (including ones that land after the client saw the error, D7), asymmetric network partitions, and clock skew. The limits are parameters, because a simulated seed cannot hold a transaction near 10 MB (D12).
* `KvStore` lets a caller start several reads before waiting for any. `begin` fetches the read version, every transaction gets a timeout (FDB sets none by default), and a wait slot is reused only after its callback has come (`docs/decisions/0001-fdb-callbacks.md`).
* Build the `@budget`-gated order-preserving key codec (D5), versioned row codec with >100 kB chunking (D5), and random 128-bit keyless row ID generator (D4).
* Build `tenax-txn` with `linear` transaction handles, write buffer (statement-level visibility, merged range scans, savepoint stack), shard-prefixed commit markers, and fail-closed `m_gc_watermark` sweeper + `linear CommitUnknownToken` recovery logic (D7).
* Bootstrap `pg_catalog` from PostgreSQL 18 `*.dat` files (D2), implement `\xff/metadataVersion` cache validation, per-object schema and name key fencing, and transaction-local catalog overlays (D8), and expose `pg_catalog` tables to plain `SELECT`.
* Wire **multi-node Blood DST**: spin up 3–5 simulated stateless `tenax-server` instances under `Tasks.Deterministic` + `SimClock` + `SimNet` + `SimKvStore`, with both workloads and fault schedules drawn from `std.Tape`, checked by an Elle/linearizability strict-serializability history checker.

**Exit criteria:**
* [ ] Codec PBT passes for key-codec order preservation (all Phase 1 types, `ASC`/`DESC`, `NULLS FIRST`/`LAST`, `numeric`), row-codec round-trips, chunked rows >100 kB, and `@budget(max_heap_allocs: 0, max_buffer_copies: 0)`.
* [ ] **Stateful `SimKvStore` ↔ FDB 8.0 conformance PBT** passes across randomized `std.Tape` operation sequences (reads, range scans, writes, clears, conflict ranges, concurrent commits).
* [ ] **Stateful transaction/savepoint model PBT** passes comparing `tenax-txn` + write buffer against a naive in-memory reference database.
* [ ] `pkg/verify` proves the D7 marker, fence and GC protocol never violates linearizability under arbitrary partition durations, **including an original commit that lands at any point during or after resolution**. Removing the fence from the model must make this check fail.
* [ ] Multi-node Blood DST passes on marker recovery vs. GC watermark races (verifying fail-closed `08007` whenever `txn_epoch <= gc_watermark`) and concurrent DDL/DML fencing via schema and name keys: DDL aborts every write transaction that used the object or name, and no transaction that did not.
* [ ] `SELECT typname FROM pg_type` and `SELECT proname FROM pg_proc` return exact bootstrap data.

### Milestone 3: Core SQL, Transactions, Algebraic PBT & `COPY`

* Implement `tenax-binder` with PostgreSQL catalog-driven overload resolution and implicit coercions.
* Implement Phase 1 scalar types (`bool`, `int2`, `int4`, `int8`, `float4`, `float8`, `numeric`, `text`, `varchar`, `char(n)`, `name`, `bytea`, `date`, `time`, `timestamp`, `timestamptz`, `interval`, `uuid`, `oid`, `reg*`) and core Tier A built-in OIDs.
* Implement DDL (`CREATE`/`ALTER`/`DROP TABLE`, `SCHEMA`, `DATABASE`, `TEMP TABLE` per M0 audit, no-op `VACUUM`/`ANALYZE` if required by M0 audit) and DML (`INSERT`, `UPDATE`, `DELETE`, `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`, `RETURNING`, `TRUNCATE`).
* Implement PK point lookups, PK range scans, and full table scans via closed-enum Volcano operators over `std.mem.Arena`.
* Implement full transaction lifecycle (`BEGIN`/`COMMIT`/`ROLLBACK`, savepoints, error-aborts-transaction, implicit-statement auto-retry, `commit_unknown_result` resolution).
* Implement `COPY FROM`/`TO` (`STDIN`/`STDOUT` and server-side files) as specified in D6: all-or-nothing by default, chunked only with `tenax.copy_chunked` or `CHUNKED true`.
* Implement row-locking clauses as conflict ranges, with `0A000` for `NOWAIT` and `SKIP LOCKED` (D6).
* Implement native Blood equivalents for the regression suite's C helper functions declared in `test_setup.sql`, resolved by symbol name.

**Exit criteria:**
* [ ] `test_setup.sql` runs cleanly against Tenax.
* [ ] First Tier A test group (`boolean`, `int2`, `int4`, `int8`, `text`, `varchar`, `char`, basic `insert`/`select`) passes in order-aware mode.
* [ ] **Algebraic type PBT** passes for all Phase 1 types: reflexivity, symmetry, transitivity, and strict hash/equality coherence (`a = b ⇒ hash(a) == hash(b)`, including `1.0::numeric = 1.00::numeric`, `-0.0 = 0.0`, `char(n)` padding).
* [ ] **Wire text-vs-binary PBT** passes for all Phase 1 types against PostgreSQL 18.
* [ ] **`std.Tape`-shrunk differential expression fuzzing** against the PostgreSQL 18 oracle passes for the fixed CI seed budget.
* [ ] `COPY` tests pass: a default `COPY` over 10 MB writes nothing and names both opt-ins; a chunked one loads fully; a chunked one that fails partway reports exactly the rows that were committed; chunked inside an explicit transaction is rejected.
* [ ] Two transactions that `SELECT ... FOR UPDATE` the same row never both commit.

### Milestone 4: Partition Tolerance, Failover & Rebalancing Proof (DST + Real Cluster)

Executed early so distributed failure semantics are hardened before complex relational execution lands.

* **Multi-node Blood DST partition gate:** Run bank-transfer (conservation of balance), append-only linearizability (every acknowledged write readable; zero unacknowledged duplicates), unique-constraint, and concurrent-DDL workloads across 3–5 simulated Tenax nodes under `std.Tape`-driven asymmetric partitions, blackholes, coordinator/storage latency spikes, clock skew, `commit_unknown_result` storms, and SQL-node crashes, verified by a strict-serializability checker with automatic shrinking to `bt1_` replay tokens.
* **Real-cluster Jepsen-style chaos harness (`tenax-testkit`):** Deploy a replicated multi-process FDB 8.0.1+ cluster (double/triple redundancy, 3+ coordinators, 5+ storage servers) and 3 stateless `tenax-server` nodes behind a TCP load balancer in Docker Compose. Inject real network partitions (`iptables`/`tc`/netns):
  * Minority vs. majority FDB coordinator splits (verify quorum keeps serving; minority fails closed; zero split-brain).
  * Asymmetric SQL-node ↔ FDB partitions and packet blackholes mid-commit (verify `commit_unknown_result` marker + `08007` fail-closed behavior).
  * Process kills (`SIGKILL`) and freezes (`SIGSTOP`/`SIGCONT`) on FDB storage servers, TLogs, coordinators, and SQL nodes.
* **Locality & rebalancing proof:** Build the `tenax-server` locality report command showing per-table/per-index FDB shard distribution and hot ranges; run live scale-out (add storage processes) and scale-in (exclude storage processes) under continuous load.
* **Benchmark runner (`docs/BENCHMARKS.md`):** Pin the tools and build the `tenax-testkit` runner (start cluster, load, run, check, write one result file). First workloads: KV and YCSB. Record results; do not tune for them.

**Exit criteria:**
* [ ] Multi-node Blood DST partition gate passes across the fixed CI seed suite (plus an extended nightly randomized seed budget) with zero strict-serializability violations.
* [ ] Real-cluster Jepsen-style partition and fault schedule holds all invariants across minority/majority splits, asymmetric blackholes, and process kills.
* [ ] Killing a SQL node drops only its own sockets; other SQL nodes continue uninterrupted.
* [ ] Unmodified schemas (zero manual shard keys) spread across ≥3 FDB storage servers in the locality report.
* [ ] Live storage-node addition and exclusion complete under load with only retryable client errors.
* [ ] KV and YCSB run to completion against the 3 SQL nodes, with result files committed.

### Milestone 5: Relational Breadth & Metamorphic Planner PBT

* Secondary and unique B-tree indexes (composite, expression, partial, `INCLUDE` covering columns), transactionally maintained in the same FDB transaction as row writes; planner index selection and index-only scans.
* `CHECK` and `FOREIGN KEY` constraints with referential actions (`CASCADE`, `SET NULL`, `SET DEFAULT`, `RESTRICT`).
* Joins (nested loop, `scope`-batched concurrent index nested loop, hash join, merge join), `GROUP BY`, aggregates, `HAVING`, `DISTINCT`, set operations (`UNION`/`INTERSECT`/`EXCEPT`), scalar and correlated subqueries, CTEs (`WITH` and `WITH RECURSIVE`), `INSERT ... ON CONFLICT`.
* Epoch-fenced sequences (D9), `SERIAL`/`IDENTITY` columns, simple views, `PREPARE`/`EXECUTE` with `metadataVersion` invalidation.
* `psql` meta-commands (`\d`, `\dt`, `\di`, `\d <table>`) and the `pg_catalog` helper functions they depend on (`pg_get_expr`, `format_type`, `pg_get_indexdef`, etc.).

**Exit criteria:**
* [ ] Tier A groups for joins, aggregates, subqueries, set operations, constraints, B-tree indexes, and sequences pass in order-aware mode.
* [ ] **Metamorphic planner PBT** passes: `SeqScan(Q) ≡ IndexScan(Q) ≡ IndexOnlyScan(Q)` plus SQLancer-style **TLP** (Ternary Logic Partitioning) and **NoREC** properties across `std.Tape`-generated schemas and queries.
* [ ] Multi-node Blood DST + `pkg/verify` pass for concurrent `nextval`/`setval`/`ALTER SEQUENCE`, unique-index contention, and prepared-statement invalidation under concurrent DDL.
* [ ] `pgbench` initializes and runs its TPC-B-like workload against a 3-node Tenax cluster.
* [ ] sysbench OLTP and the TPC-C derived workload run unmodified at small sizes on the same cluster, and the TPC-C consistency checks pass.
* [ ] `std.Tape`-shrunk differential fuzzing extended to joins, aggregates, and subqueries runs clean against the oracle.

### Milestone 6: Tier A Regression Climb (Phase 1 Compatibility Gate)

Parallelizable agent loop (one failing Tier A file per agent, leveraging Blood's sub-second incremental verification):
1. Pick the highest-leverage failing Tier A file from the scoreboard.
2. Minimize the first failing statement and confirm exact PostgreSQL 18 oracle output.
3. Classify: missing feature, engine bug, or legitimate Tier C/ledger candidate.
4. Fix the general behavior, add a shrinking PBT or `bt1_` regression test, and rerun Tier A.

**Exit criteria:**
* [ ] 100% of Tier A passes in order-aware mode serially and under PostgreSQL's `parallel_schedule` concurrency, with the ledger empty or owner-approved.
* [ ] Strict-mode Tier A rate and full-suite (Tier A + B + C) pass rates publish on every commit.

### Milestone 7: Real-World Applications & Phase 1 Benchmarks

* Run every benchmark in `docs/BENCHMARKS.md` that works by now (KV, YCSB, sysbench, TPC-C derived, `pgbench`) on a 3-node cluster.
* Run the first version of the performance-under-faults benchmark (`docs/BENCHMARKS.md` Section 5): baseline, disk stalls, network failures and node restarts, on at least five FDB machines (containers are fine on the development machine), with the TPC-C consistency checks afterwards.
* Run the same benchmarks against PostgreSQL 18 and YugabyteDB on the development machine, one database at a time with the same limits. No milestone gate needs rented machines.
* Run the PostgreSQL backend test suites of Django and SQLAlchemy; triage every failure into `missing-tier-b-feature`, `optimistic-retry-app-assumption`, or `bug`.
* Deploy **Gitea** (Go) and **Keycloak** (Java), unmodified, and run end-to-end smoke suites.
* Restore a plain-format `pg_dump` of a Tier A schema from vanilla PostgreSQL 18 into Tenax (with chunked `COPY` enabled) and compare the contents.
* **Measure transaction lifetimes** in both applications: how many transactions pass 1, 3 and 5 seconds, and how many fail with `40001`. PostgreSQL connections commonly sit idle inside open transactions, so the 5-second limit may hurt more applications than expected. The owner uses this data to decide whether Section 12 should move earlier.
* Publish the baselines next to the CockroachDB and YugabyteDB reference numbers, explain the gaps, and propose performance targets to the owner. From here on, CI fails on a large regression against the previous commit.

**Exit criteria:**
* [ ] The first performance-under-faults run passes: TPC-C consistency checks hold, no acknowledged commit is lost, and throughput recovers after every fault without intervention.
* [ ] Baselines for every Phase 1 benchmark are published, with commands and raw output.
* [ ] ORM suite pass rates and triage reports are committed to the scoreboard.
* [ ] Both unmodified applications pass smoke flows.
* [ ] The `pg_dump` restore matches the source.
* [ ] The owner has the transaction-lifetime report and has set performance targets.

---

## 6. Phase 2 — Scale, Online DDL, Native FDB Wire Client & Full-Stack Simulation (Milestones 8–10)

Phase 2 removes Phase 1's operational scaling cliffs, introduces the pure-Blood FDB 8.0 wire client, and upgrades deterministic simulation to include `fdbserver` 8.0's own C++20 Buggify engine.

### Milestone 8: F1 Online Schema State Machine & Resumable Backfill

* Implement the `ABSENT → DELETE_ONLY → WRITE_ONLY → PUBLIC` schema-change state machine (D15) in `tenax-catalog` and `tenax-server`, verified with `pkg/verify`.
* Implement durable DDL job state under `("sys", "ddl", job_id)` with resumable, lease-protected range backfill workers in `tenax-server` so `CREATE INDEX`, `CREATE UNIQUE INDEX`, `ADD CONSTRAINT` (validated `CHECK`/`FOREIGN KEY`), and column default/rewrite backfills work cleanly on tables far larger than 10 MB without blocking live OLTP traffic.
* Handle backfill cancellation, unique-violation abort rollback (reverting `WRITE_ONLY → DELETE_ONLY → ABSENT` and range-clearing partial index keys), and worker crash failover.

**Exit criteria:**
* [ ] `pkg/verify` proves zero state-machine safety violations across all interleavings of `ABSENT`/`DELETE_ONLY`/`WRITE_ONLY`/`PUBLIC`.
* [ ] Multi-node Blood DST (`std.Tape`-shrunk fault schedules) proves zero index-to-row divergence when `CREATE INDEX` and `ADD CONSTRAINT` run concurrently with random `INSERT`/`UPDATE`/`DELETE`, SQL-node crashes, and network partitions.
* [ ] Real-cluster test builds a unique secondary index online on a >1 GB live table under continuous writes with zero downtime and exact post-build consistency verification.
* [ ] An online index build during the TPC-C derived workload is added to the performance-under-faults benchmark, with its effect on throughput and latency published.

### Milestone 9: Horizontal Write Scaling, Incremental Catalog & Batched Maintenance DML

* Implement hot-range monitoring in `tenax-server` (combining FDB 8.0 boundary/metrics inspection with SQL-node write-rate telemetry).
* Implement **hash-salted / write-sharded indexes and primary keys** (D4): opt-in syntax/storage parameter plus automatic hot-range advisory/re-bucketing via Milestone 8's online schema backfill, with `N`-way parallel merge-scans in `tenax-executor` preserving `ORDER BY` semantics.
* Upgrade `tenax-catalog` from full-snapshot reload on `\xff/metadataVersion` bump to per-object incremental cache invalidation (preventing catalog-reload storms on clusters with thousands of tables).
* Add explicit batched auto-commit DML execution for bulk maintenance (`UPDATE`/`DELETE` outside explicit transactions when opted in or configured for bulk jobs), preserving strict atomicity for all explicit `BEGIN ... COMMIT` transactions.

**Exit criteria:**
* [ ] Metamorphic planner PBT passes for `HashSaltedScan(Q) ≡ SeqScan(Q)` across range predicates and `ORDER BY`.
* [ ] Sequential `SERIAL` insert benchmark demonstrates linear horizontal throughput scaling when hash-salted across storage servers compared to raw monotonic baseline.
* [ ] KV and TPC-C derived throughput is measured while adding nodes one at a time, each a container with the same CPU, memory and disk limits on the development machine, and the scaling curve is published.
* [ ] Incremental catalog cache invalidation passes multi-node Blood DST with <1 ms reload overhead on a 10,000-table schema.

### Milestone 10: Pure-Blood FDB 8.0 Wire Client (`tenax-fdb-wire`) & Full-Stack `fdbserver` 8.0 Simulation

**Runs as a parallel track.** It depends only on the `KvStore` interface and the Milestone 4 suites, and touches only `tenax-fdb-wire` and `tenax-testkit`, so it may start after Milestone 4 and run alongside Phases 2 and 3. No Phase 3 milestone waits for it except Milestone 14.

* **Scope 2 — Pure-Blood FDB 8.0 Wire Client (`tenax-fdb-wire`):**
  * Implement the FDB 8.0.x wire protocol natively in pure safe Blood over `needs { Net, Clock, Tasks }`, taking high-level architectural inspiration from `libfdb_c` and `fdbgo` (cluster-file parsing, coordinator discovery, client-DB-info tracking, key-location cache, GRV/commit proxy routing, conflict-range serialization, versionstamp mutations, and retry loops) while deriving exact binary RPC framing from FDB 8.0.x source.
  * Keep `tenax-fdb-ffi` (`libfdb_c` 8.0.1+) permanently available via runtime configuration flag and as the differential test oracle.
* **Full-Stack `fdbserver` 8.0 C++20 Simulator Bridge:**
  * Build `tenax-fdb-sim`, a shared library that the released `fdbserver` loads through its `External` workload with the C API, so Tenax transaction, marker-recovery, sequence-epoch, and online-DDL workloads run directly inside its Buggify deterministic simulator.
  * Give each simulated SQL node its own OS thread and hand control over strictly in turn, so the engine keeps its direct style and the run stays deterministic (`docs/decisions/0004-fdbserver-simulator-bridge.md`).
  * Run every seed twice and compare both FDB's `Unseed` and a hash of all events, because invariants alone do not reveal nondeterminism. Name the fault workloads in the test file and count what reaches Tenax.
  * This tests Tenax over `libfdb_c`. `tenax-fdb-wire` cannot run there, so `SimNet` stays its test.

**Exit criteria:**
* [ ] **FDB 8.0 RPC framing PBT** (`std.Tape`) passes round-trip and malformed-packet resilience tests for every supported FDB 8.0 wire message.
* [ ] **Stateful differential conformance PBT** (`tenax-fdb-wire` ↔ `tenax-fdb-ffi`) passes across randomized `std.Tape` transaction sequences against a live FDB 8.0.1+ cluster.
* [ ] **`SimNet` TCP-level DST** passes for `tenax-fdb-wire` under packet fragmentation, proxy failover, coordinator elections, and mid-commit TCP resets.
* [ ] The full Milestone 4 real-cluster Jepsen partition suite passes with `tenax-fdb-wire` enabled as the active backend.
* [ ] Full-stack `fdbserver` 8.0 Buggify simulation runs cleanly in CI (fixed seed pack) and nightly soak runs with zero strict-serializability, marker-safety, or online-DDL consistency failures.

---

## 7. Phase 3 — v1.0 Logical PostgreSQL Completeness & Production Readiness (Milestones 11–14)

Phase 3 completes Tier B logical PostgreSQL compatibility and hardens Tenax for production deployment.

### Milestone 11: Complex Data Types, GIN Inverted Indexes & ICU Collations

* Implement full PostgreSQL array types (multi-dimensional, slicing, array operators/aggregates), `json` and `jsonb` (binary storage, path queries, containment `@>`, existence `?`, full `jsonb_*` OID family), range types, domains, enums, and composite types.
* Implement **GIN inverted indexes** (D16) on FDB for `jsonb`, arrays, and `tsvector`/`tsquery` full-text search, integrated with Milestone 8 online backfill.
* Implement **ICU collations** (D11): `CREATE COLLATION`, per-column/per-expression `COLLATE`, and ICU sort-key encoding inside the `@budget`-gated order-preserving key codec (D5).

**Exit criteria:**
* [ ] Tier B test groups for arrays, `json`/`jsonb`, enums, domains, ranges, full-text search, GIN indexes, and ICU collations pass in order-aware mode.
* [ ] Algebraic hash/equality PBT, wire text-vs-binary PBT, and ICU sort-order PBT pass against PostgreSQL 18 across Unicode, `jsonb`, and multi-dimensional array edge cases.
* [ ] Multi-node Blood DST passes for GIN online index backfill under concurrent `jsonb`/array updates and partitions.

### Milestone 12: Procedural SQL, Triggers, Analytics & Partitioning

* Implement **`PL/pgSQL`** parser/compiler/interpreter (variables, control flow, cursors, `EXCEPTION` blocks mapped onto savepoints, `RECORD` types, `RETURN NEXT`/`RETURN QUERY`) and SQL-language functions (`CREATE FUNCTION`/`PROCEDURE`).
* Implement **triggers** (`BEFORE`/`AFTER`, `ROW`/`STATEMENT`, `INSTEAD OF`, transition tables) executing atomically inside the statement's write buffer.
* Implement **window functions** (`OVER`, `PARTITION BY`, `ORDER BY`, frame clauses `ROWS`/`RANGE`/`GROUPS`, `FILTER`, `WITHIN GROUP` ordered-set aggregates, `GROUPING SETS`/`CUBE`/`ROLLUP`).
* Implement **declarative table partitioning** (`RANGE`, `LIST`, `HASH` partition routing, partition pruning, `ATTACH`/`DETACH PARTITION` via D15), updatable views, materialized views (`REFRESH MATERIALIZED VIEW`), generated columns (`STORED`), and `MERGE`.

**Exit criteria:**
* [ ] Tier B test groups for `plpgsql`, triggers, window functions, partitioning, views, generated columns, and `MERGE` pass in order-aware mode.
* [ ] Multi-node Blood DST passes for `PL/pgSQL` `EXCEPTION` savepoint recovery under `40001`/`commit_unknown_result` and concurrent `ATTACH`/`DETACH PARTITION` under partitions.
* [ ] `std.Tape`-shrunk differential fuzzing extended to window functions, CTEs, triggers, and `JSONB`/array queries runs clean against the oracle.

### Milestone 13: Cost-Based Planner, Statistics & Tier B Regression Climb (v1.0 Compatibility Gate)

* Implement `ANALYZE` writing PostgreSQL-compatible column statistics (null fraction, distinct count, MCVs, histograms) into FDB catalog tables (`pg_statistic`).
* Upgrade `tenax-planner` to a cost-based optimizer accounting for FDB network RTT, range-scan bandwidth, batched index lookups, hash-salt fanout, and join-order selectivity.
* Execute the parallel agent regression climb across all remaining **Tier B** test files.

**Exit criteria:**
* [ ] **100% of Tier A + Tier B** passes in order-aware mode (serially and in parallel) with frozen expected files and an empty or owner-approved ledger.
* [ ] Metamorphic planner PBT passes verifying `CostPlan(Q) ≡ SeqScan(Q)` across complex multi-join, subquery, and partitioned workloads.
* [ ] Cost-based planner demonstrably outperforms Phase 1 rule-based plans on the TPC-H derived workload, and is no slower on the TPC-C derived one.

### Milestone 14: Production Security, Operations & v1.0 Certification

* **Security:** Native TLS termination on `tenax-wire` using Blood's `pkg/tls` behind a replaceable interface (D17), full PostgreSQL roles & privilege enforcement (`CREATE ROLE`, `GRANT`/`REVOKE`, ownership checks), and Row-Level Security (`CREATE POLICY`, `ENABLE ROW LEVEL SECURITY`).
* **Kubernetes & Operations:** Production Kubernetes manifests/Helm chart (stateless `tenax` Deployment + PDB + HPA paired with FoundationDB Kubernetes Operator), Prometheus metrics, OpenTelemetry tracing, structured audit logging, and graceful SQL-node drain.
* **Backup & Restore (FDB 8.0):** Point-in-time recovery (PITR) and cluster/database backup/restore CLI built cleanly over FDB 8.0's `fdbbackup`/`fdbrestore` (including range-targeted Bulk Dump/Load) with automated post-restore consistency verification via FDB 8.0's partition-independent `range_digest`.
* **v1.0 Certification Soak:** Long-running multi-node certification combining Blood DST, `fdbserver` 8.0 Buggify simulation, real-cluster Jepsen partition chaos (on `tenax-fdb-wire`), TPC-C, and full Django/SQLAlchemy/application suites.
* **v1.0 benchmark report:** Repeat every benchmark in `docs/BENCHMARKS.md`, including the performance-under-faults run with phases 1–6 in one continuous run, and publish it next to the CockroachDB and YugabyteDB reference numbers.

**Exit criteria:**
* [ ] Tier B privilege and RLS test suites pass; TLS + RBAC security tests pass.
* [ ] Backup/restore + PITR + `range_digest` verification passes against active write workloads with zero data loss up to the restore timestamp.
* [ ] The performance-under-faults run passes phases 1–6, the owner's performance targets are met, and the v1.0 benchmark report is published.
* [ ] v1.0 certification soak completes with zero data-integrity, serializability, or partition-recovery violations, on both Linux x86-64 and arm64, against an FDB 8.0.x release that is not marked as a pre-release.

---

## 8. PostgreSQL Regression Suite: Tiers & Ledger

Exact file assignments are derived from PostgreSQL 18's `parallel_schedule` during Milestone 0 and locked in `testkit/tiers.toml`. Only the project owner may reclassify a file between tiers.

| Tier | Contents | Gate |
|---|---|---|
| **Tier A** | Core scalar types, expressions, basic DDL/DML, `SELECT`, joins, aggregates, subqueries, CTEs, set ops, transactions, savepoints, constraints, B-tree indexes, sequences, `COPY`, prepared statements (plus any M0-audited `test_setup.sql` prerequisites). | Phase 1 (MVP) — 100% pass (order-aware) |
| **Tier B** | `PL/pgSQL`, SQL functions, triggers, complex/updatable views, materialized views, window functions, `GROUPING SETS`, arrays, `JSON`/`JSONB`, ranges, enums, domains, GIN indexes, full-text search, ICU collations, declarative partitioning, `MERGE`, roles/privileges, RLS, generated columns. | Phase 3 (v1.0) — 100% pass (order-aware) |
| **Tier C** | Physical storage & maintenance tests: `ctid`, physical `VACUUM`/page counts, tablespaces, `GiST`/`SP-GiST`/`BRIN`/hash index internals, replica identity, 2PC, lock-wait/isolation concurrency tests, `EXPLAIN` plan-shape tests. | Permanently out of scope; tracked on scoreboard |

### The Ledger (`testkit/ledger.toml`)

Any accepted difference inside Tier A or Tier B must be explicitly recorded with `(file, statement, category, one-line justification)` and approved by the owner. Allowed categories: `plan-output`, `physical`, `unordered-limit`, `concurrency-model`, `out-of-scope`. The CI scoreboard always prints **ledger count alongside pass rate** so ledger growth cannot mask regressions.

---

## 9. Nine-Layer Verification, DST & PBT Pyramid

Because PostgreSQL's own regression suite only validates single-node SQL behavior, Tenax enforces a nine-layer verification pyramid where **DST and PBT run on every push**:

| Layer | What It Proves | Tooling & Phase |
|---|---|---|
| 1. **Algebraic, Codec & Wire PBT** | Key/row codec order preservation, chunking, `@budget` zero-alloc/zero-copy, hash/equality coherence (`a = b ⇒ hash(a) == hash(b)`), ICU sort keys, PG wire & FDB 8.0 RPC framing, text-vs-binary round-trips. | `std.Tape` shrinking + `bt1_` replay tokens (Ph. 1+) |
| 2. **Stateful Conformance & Model PBT** | `SimKvStore` ↔ real FDB 8.0 equivalence; `tenax-fdb-wire` ↔ `tenax-fdb-ffi` equivalence; `tenax-txn` + write buffer ↔ naive reference DB. | `std.Tape` stateful command generators (Ph. 1+; Ph. 2 M10) |
| 3. **Finite-State Model Checking** | Exhaustive state-space verification of wire sessions, D7 marker-vs-GC protocol, D9 sequence epochs, and D15 F1 online DDL state machine. | Blood `pkg/verify` (Ph. 1+) |
| 4. **Metamorphic Planner PBT** | Physical plan choice never alters results (`SeqScan ≡ IndexScan ≡ IndexOnlyScan ≡ HashSaltedScan ≡ CostPlan`), plus SQLancer TLP & NoREC properties. | `std.Tape` schema/query generator (Ph. 1 M5+) |
| 5. **PostgreSQL Regression Suite** | Exact SQL/type/error compatibility against frozen PG 18 expected output. | `tenax-testkit` + live PG 18 oracle (Ph. 1 Tier A; Ph. 3 Tier B) |
| 6. **Shrunk Differential Fuzzing** | Unseen randomly generated SQL queries compared live against PG 18 oracle and shrunk to minimal reproducers. | `std.Tape` SQL generator + PG 18 oracle (Ph. 1+) |
| 7. **Blood Multi-Node DST** | Strict serializability across 3–5 stateless SQL nodes, `commit_unknown_result` vs. GC watermark races, DDL/sequence fencing, F1 online DDL, `tenax-fdb-wire` TCP resets, GIN backfill, and `PL/pgSQL` savepoint recovery under asymmetric partitions, blackholes, clock skew, and crashes. | `Tasks.Deterministic` + `SimClock` + `SimNet` + `SimKvStore` + `std.Tape` fault shrinking + Elle/linearizability checker (Ph. 1+ mandatory gate) |
| 8. **Real-Cluster Jepsen Chaos** | Real TCP/FDB 8.0 cluster behavior under minority/majority coordinator splits, asymmetric SQL↔FDB partitions, packet blackholes, mid-commit disconnects, process kills/pauses, and live storage rebalancing. | Docker Compose / K8s + `iptables`/`tc` fault harness (Ph. 1 M4+; Ph. 2 M10; Ph. 3 soak) |
| 9. **Full-Stack `fdbserver` 8.0 Buggify & App Suites** | End-to-end Tenax workloads inside `fdbserver` 8.0's C++20 simulator, plus TPC-C, `pgbench`, Django, SQLAlchemy, and unmodified open-source apps. | `fdbserver` 8.0 simulator bridge (Ph. 2 M10+) + app suites (Ph. 1 M7+) |

---

## 10. Working Agreement for Parallel Coding Agents

* **Coordination:** The `subagent` skill defines how work is split, isolated in worktrees, reviewed and integrated. There are no lock files; the orchestrator gives concurrent workers disjoint files. Every brief that touches Blood code tells the worker to load the `blood` skill first.
* **Small, atomic changes:** One behavior or bug fix per change, always paired with shrinking PBT or `bt1_` DST regression tests.
* **Commits:** The owner has given standing permission for the main session to commit and push each change to `main` once it has verified it. Orchestrators and workers never commit.
* **Owner decisions:** Work stops at the end of every milestone until the owner approves. Changes to Section 4, ledger entries, tier changes and dependency changes always need the owner. The weekly Blood upgrade is the one exception.
* **Weekly Blood upgrade:** A separate change that updates the `toolchain` pin, `docs/VERSIONS.md`, and the vendored skill with its version in `AGENTS.md`, then runs every gate. If anything fails and cannot be adapted, keep the old pin and report the problem upstream.
* **CI:** The repository is public and uses only GitHub-hosted runners: the gate below on every push, longer random-seed runs nightly, and arm64 before each milestone gate. **Never register a self-hosted runner on this repository**, because pull requests from strangers could run code on it. Suites too heavy for hosted runners (long real-cluster chaos runs, long `fdbserver` simulations) are run by hand on the development machine before each milestone gate, with results recorded in `docs/STATUS.md`.
* **Mandatory pre-merge CI gate:**
  1. Blood incremental typecheck, `linear` check, and `@budget` checks.
  2. All Layer 1–4 PBT and `pkg/verify` suites (including fixed-seed stateful `SimKvStore` conformance and metamorphic planner PBT once unlocked).
  3. Current milestone's PostgreSQL regression tier.
  4. Fixed-seed `std.Tape` differential SQL fuzz budget.
  5. Fixed-seed Blood multi-node DST partition pack (plus all committed `bt1_` regression tokens).
* **Concurrency lanes:** `tenax-builtins`, `tenax-types`, and Milestone 6 / Milestone 13 regression climbs parallelize cleanly across agents. `tenax-storage`, `tenax-txn`, `tenax-catalog`, and `tenax-binder` are shared foundations and must be modified serially.
* **Status hygiene:** Update `docs/STATUS.md` after every merge with current scoreboard numbers, ledger size, open ADRs, and active `bt1_` replay-seed regressions.

---

## 11. Known Risks & Explicit v1.0 Operational Limits

* **PostgreSQL compatibility long tail:** `numeric` precision, date/time/timezone edge cases, implicit coercions, and `PL/pgSQL` corner cases carry deep subtleties. Mitigate aggressively with continuous `std.Tape`-shrunk differential fuzzing against the live PG 18 oracle.
* **Optimistic `40001` retries in v1.0:** Applications assuming PostgreSQL's lock-waiting `READ COMMITTED` behavior must retry `40001` errors on hot-row contention until the post-v1.0 Percolator layer (Section 12) is added.
* **5-second / 10 MB explicit transaction ceiling in v1.0:** Long-running interactive transactions or multi-10-MB atomic migrations fail cleanly until Section 12 is implemented; bulk loads and DDL are solved in Phase 1–2 via opt-in chunked `COPY`, batched maintenance DML, and F1 online DDL. Milestone 7 measures how much this hurts real applications.
* **Blood is pre-alpha:** Weekly releases may break code, the ownership checker accepts some unsafe programs, and compiler bugs can look like engine bugs. Mitigated by an exact pin, weekly upgrades behind every gate, and Milestone P.
* **FDB 8.0 is marked pre-release:** Mitigated by taking patch releases promptly and the v1.0 certification requirement in D3.
* **Interpreted DST is slow and small:** Milestone P measured about 1,000 minimal transactions per second per process and about 2,400 per seed (D12). If Milestone 2's own measurement leaves too little to find real bugs, escalate to the owner.
* **One OS thread per waiting task:** Blood stops at 256 to 512 threads per process, so a careless wait can stop a whole SQL node. Mitigated by the rule in D18 and the idle-connection gate in Milestone 1. Check on every Blood upgrade whether the limit is gone.
* **FDB 8.0 wire protocol maintenance (`tenax-fdb-wire`):** FoundationDB's internal RPC wire protocol is not guaranteed stable across major versions. Mitigated by pinning FDB 8.0.x, retaining `tenax-fdb-ffi` (`libfdb_c`) as a permanent fallback and differential oracle, and running continuous stateful conformance PBT between both clients.
* **Analytical full-table scans:** Because FDB has no storage-side filter pushdown, wide analytical scans move every examined row over the network. Tenax v1.0 targets OLTP and indexed operational queries.
* **Monotonic key hotspots:** Mitigated in Phase 1 for keyless tables via random 128-bit IDs and in Phase 2 for sequential primary keys/timestamps via hash-salted indexes (D4).

---

## 12. Post-v1.0 Architectural Blueprint: Percolator-Style MVCC & Write-Intent Slow Path

This section documents how to add **arbitrary-duration (>5s) transactions, arbitrary-size (>10 MB) atomic transactions, and PostgreSQL lock-waiting semantics (`READ COMMITTED`, `SELECT ... FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`)** after v1.0 without rewriting `tenax-parser`, `tenax-binder`, `tenax-planner`, or `tenax-executor`.

### 12.1 Capability Boundaries Kept Ready from Phase 1

To make this additive rather than a rewrite, `tenax-txn` and `tenax-storage` enforce two boundaries starting in Milestone 2:
1. `tenax-executor` never calls raw FDB APIs directly; it calls `tenax-txn::TxnContext` capability methods (`get`, `scan`, `put`, `delete`, `lock_row`, `refresh_statement_snapshot`).
2. Every row key payload produced by D5 includes a version header byte so MVCC-encoded values/intents can coexist with v1.0 unversioned rows via online format upgrade.

### 12.2 Dual-Path Execution Model

Keep v1.0's 1:1 FDB transaction as the **fast path** (zero extra overhead for short OLTP work). Route a transaction onto the **Percolator slow path** automatically (or on explicit escalation) when any of the following occur:
* The transaction requests row-level locking (`SELECT ... FOR UPDATE` / `FOR SHARE` / `NOWAIT` / `SKIP LOCKED`).
* Buffered writes cross a promotion threshold (e.g., 4 MB, well below FDB's 10 MB limit).
* Transaction elapsed duration approaches FDB's 5-second wall (e.g., 3 seconds) or the session explicitly enables long-transaction mode.
* A `READ COMMITTED` statement encounters contention requiring lock-wait and re-evaluation rather than `40001`.

### 12.3 Storage Schema on FDB

Add three keyspaces inside FDB:

```
txn record:      ("sys", "ptxn", shard_byte, txn_id)                           -> { state: PENDING | COMMITTED(commit_ts) | ABORTED,
                                                                                   heartbeat_ts, priority, isolation }
write intent:    (db, "i", table_oid, pk_cols...)                              -> { txn_id, start_ts, lock_mode: EXCLUSIVE | SHARED,
                                                                                   staged_value_or_tombstone }
mvcc version:    (db, "v", table_oid, pk_cols..., inv(commit_ts))              -> versioned row payload (or tombstone)
```

* **Timestamps (`start_ts`, `commit_ts`):** Sourced from FDB's own strictly monotonic 64-bit read/commit versionstamps (no external HLC or TrueTime clock hardware required, because FDB's sequencer already provides a strictly serializable cluster-wide logical clock).

### 12.4 Protocol Mechanics

1. **Staging writes (arbitrary size & duration):** Instead of holding all mutations in SQL-node RAM until one 10 MB FDB commit, the slow path writes **write-intent keys** directly into FDB in bounded FDB sub-transactions (e.g., 2 MB batches), each referencing the transaction's single `txn_record` (`state = PENDING`).
2. **Liveness & heartbeats:** While a slow-path transaction is open past 5 seconds, the owning SQL node periodically updates `heartbeat_ts` on its `txn_record` in a tiny FDB transaction (e.g., every 1 second).
3. **Atomic commit point:** `COMMIT` executes a single atomic FDB transaction that verifies `txn_record.state == PENDING` and flips it to `COMMITTED(commit_ts)` using FDB's atomic versionstamp. At that exact instant, all staged intents across the entire cluster become logically committed—even if the transaction wrote gigabytes over 20 minutes.
4. **Async intent resolution & MVCC reads:**
   * After `COMMIT`, the SQL node asynchronously converts intents into `mvcc version` entries at `inv(commit_ts)` and deletes the intent keys.
   * Any reader encountering an unresolved intent checks the intent's `txn_record`:
     * If `COMMITTED(ts)` with `ts <= reader_read_ts`: treat the intent's value as visible (and optionally help resolve it).
     * If `ABORTED`: ignore the intent (and clean it up).
     * If `PENDING` and `heartbeat_ts` is expired beyond TTL: abort the dead transaction by atomically flipping `txn_record` to `ABORTED` (preventing stuck locks after a SQL-node crash).
     * If `PENDING` and alive: wait using **FDB watches** on the `txn_record` key, with one task watching for many transactions (D18) (or fail immediately for `NOWAIT`, or skip the row for `SKIP LOCKED`), with cycle/deadlock detection via a lightweight wait-for graph or wound-wait timestamp priority.
5. **PostgreSQL `READ COMMITTED` re-evaluation:** For `READ COMMITTED`, each statement acquires a fresh FDB read version (`statement_ts`). If an `UPDATE`/`DELETE`/`SELECT FOR UPDATE` waits on a live intent that subsequently commits, the executor re-fetches the newly committed row version and re-evaluates the `WHERE` predicate (matching PostgreSQL's `EvalPlanQual` semantics).
6. **MVCC Garbage Collection:** A background GC worker tracks the minimum active `start_ts` across all live `PENDING` transactions (minus a configurable snapshot retention window) and range-deletes superseded `mvcc version` keys older than the watermark.
7. **Fast-path ↔ Slow-path interoperability:** Fast-path 1:1 FDB transactions check the intent prefix `(db, "i", ...)` alongside the primary row key in the same FDB transaction—if an active slow-path intent is present, the fast-path transaction either aborts with `40001` or escalates onto the slow-path wait queue.

### 12.5 Required Verification Before Shipping Section 12

Adding a custom MVCC intent protocol re-introduces distributed failure modes that FDB alone shielded v1.0 from. Shipping Section 12 requires dedicated `pkg/verify`, Blood multi-node DST, and `fdbserver` 8.0 simulation proofs covering:
* Heartbeat expiration vs. slow-node pauses (ensuring a partitioned SQL node whose `txn_record` was aborted by a peer can never later flip `PENDING → COMMITTED`).
* Deadlock detection / wound-wait liveness under circular multi-row `FOR UPDATE` contention.
* MVCC GC watermark safety against long-running read-only snapshots.
* PostgreSQL's `src/test/isolation` concurrency test suite promoted out of Tier C into the active CI gate.

---

## 13. Post-v1.0 Blueprint: Built-in Versions of 20 Popular Extensions

Tenax never loads C extension modules. `CREATE EXTENSION <name>` enables a built-in Blood implementation with the same SQL names, types, operators and errors, checked against the real extension in the PostgreSQL oracle container. Until then, `CREATE EXTENSION` for these names raises `0A000` and says the extension is planned.

| Group | Extensions | Notes |
|---|---|---|
| 1. Functions and types | `uuid-ossp`, `pgcrypto`, `pg_trgm`, `citext`, `unaccent`, `hstore`, `ltree`, `btree_gin`, `fuzzystrmatch`, `intarray`, `tablefunc`, `moddatetime` | Start here. Support the B-tree and GIN operator classes; GiST ones wait for the GiST index family. `pgcrypto` uses `std.crypto`, which is unaudited. |
| 2. Server features | `pg_stat_statements`, `pg_cron`, `pgaudit`, `pg_partman`, `hypopg`, `postgres_fdw`, `pgmq` | `pg_cron` needs a leader lease so each job runs once across all SQL nodes. `pg_stat_statements` must combine statistics from all nodes. `pgmq` relies on `SKIP LOCKED`, so it needs Section 12 or its own claim protocol. |
| 3. Vector search | `pgvector` | Exact search first. Approximate indexes (HNSW, IVFFlat) over a distributed key-value store are a separate research task. |

**How the list was chosen:** Neon's published install counts, Datadog's State of Postgres 2026 (production databases) and the State of PostgreSQL surveys. `ltree` is an owner request. `btree_gin`, `fuzzystrmatch`, `intarray`, `tablefunc`, `moddatetime` and `pgmq` are judgement picks: small, useful, and in place of popular extensions that do not fit. Left out: PostGIS, TimescaleDB and Citus (too large), and `pg_repack` and `pglogical` (little use on FDB storage).

---

## 14. References

* FoundationDB 8.0 Release Notes & Known Limitations: https://apple.github.io/foundationdb/known-limitations
* FoundationDB Large Values Guidance: https://apple.github.io/foundationdb/largeval.html
* FoundationDB Layer Design & Metadata Version Key: https://pierrez.github.io/fdb-book/develop_layer/tips.html
* FoundationDB Record Layer Paper: https://arxiv.org/pdf/1901.04452
* `fdbgo` (Pure-Go FDB 7.3 client — architectural reference for Scope 2): https://github.com/apple/foundationdb / https://fdb.dev
* Google F1 Online Asynchronous Schema Change Paper: https://research.google/pubs/online-asynchronous-schema-change-in-f1/
* Percolator Paper (Large-scale Incremental Processing Using Distributed Transactions): https://research.google/pubs/large-scale-incremental-processing-using-distributed-transactions-and-notifications/
* Anomaly `blood` Language & Verification Toolchain: https://github.com/anomalyco/blood
* PostgreSQL 18 Regression Tests: https://www.postgresql.org/docs/18/regress-run.html
* `libpg_query` (PostgreSQL 18 Parser): https://github.com/pganalyze/libpg_query
* `pgfdb` (AGPL — conceptual reference only, do not copy): https://github.com/fabianlindfors/pgfdb
* Review of AI-Built Postgres Ports & Regression Suite Traps: https://blog.vonng.com/en/ai/rewrite-pg-in-rust/index.md
* Parallel Coding Agents & Oracle-Driven Engineering: https://www.anthropic.com/engineering/building-c-compiler
* Benchmark sources (CockroachDB, YugabyteDB, TPC-C): see `docs/BENCHMARKS.md` Section 6
* Neon, The 10 Most Popular Postgres Extensions: https://neon.com/blog/ten-most-popular-postgres-extensions
* Datadog, State of Postgres 2026: https://www.datadoghq.com/state-of-postgres/
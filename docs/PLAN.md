# Tenax plan

What gets built, in which order, and what must be true before each step counts as done. *How* it is built is in the topic documents; [AGENTS.md](../AGENTS.md) says which one to read when. *Why* is in the [decision records](decisions/README.md).

Tenax is a stateless, horizontally scalable, ACID-compliant, PostgreSQL-compatible SQL engine written in **Blood** on top of FoundationDB **8.0.1+ (API version 800)**.

Tenax is a serious open-source project built to production standards. It stays labelled **"not for production until Blood is"**: Blood is pre-alpha, its ownership checker has known gaps, and its cryptography and TLS are unaudited.

**Make it work, make it right, make it fast**, in that order. Phase 0 proves the stack works end to end. Phases 1–3 make it right. Speed is measured from Phase 1 on, but tuning targets are set only after Phase 1, from measured data. `docs/BENCHMARKS.md` defines the benchmarks, which follow the ones CockroachDB and YugabyteDB publish.

There are deliberately no time estimates anywhere in this plan. Do not add any.

* [Goal and phases](#goal)
* [Phase 0: Prototype](#phase-0-prototype)
* [Phase 1: MVP (Milestones 0–7)](#phase-1-mvp-milestones-07)
* [Phase 2: Scale (Milestones 8–10)](#phase-2-scale-milestones-810)
* [Phase 3: v1.0 (Milestones 11–14)](#phase-3-v10-milestones-1114)
* [Known risks and limits of v1.0](#known-risks-and-limits-of-v10)

---

## Goal

A stateless, masterless SQL server tier in Blood (`tenax`) speaking the PostgreSQL wire protocol over FoundationDB 8.0.1+. Applications connect as if to PostgreSQL. FDB provides consensus-backed replication, automatic failover, automatic sharding, and online rebalancing; Tenax provides full relational SQL semantics, catalog management, query planning/execution, distributed metadata coherence, and PostgreSQL protocol/error fidelity.

The path to **v1.0** is a prototype phase and three delivery phases:

* **Phase 0 (Prototype):** A throwaway end-to-end slice (`psql` → parser → FoundationDB) that tests the riskiest Blood and FFI assumptions before anything is built on them.
* **Phase 1 (MVP):** Core OLTP SQL, Tier A PostgreSQL compatibility, thin `libfdb_c` (API 800) FFI client (`tenax-fdb-ffi`), Blood-native multi-node deterministic simulation (`Tasks.Deterministic`, `SimClock`, `SimNet`, `SimKvStore`, `std.Tape` shrinking), `pkg/verify` finite-state model checking, ubiquitous PBT across every subsystem, and real-cluster Jepsen-style partition, failover, and rebalancing verification. Of Tier B, only the small part that real applications need (Milestone 5): some of arrays, `row_number()`, stored JSON, deferrable foreign keys and `COMMENT`.
* **Phase 2 (Scale, Online DDL, Native FDB Wire Client & Full-Stack FDB Simulation):** F1-style online schema changes, horizontal write-hotspot mitigation, a **pure-Blood FDB 8.0.x wire protocol client (`tenax-fdb-wire`, architecturally inspired by `libfdb_c` and `fdbgo` with binary RPC framing derived from FDB 8.0.x)**, and end-to-end deterministic simulation inside `fdbserver` 8.0's C++20 simulator.
* **Phase 3 (v1.0 — Near-100% Logical PostgreSQL Compatibility & Production Readiness):** Tier B SQL semantics (`PL/pgSQL`, triggers, window functions, arrays, `JSONB`, GIN indexes, ICU collations, declarative partitioning, complex views), cost-based planning, Phase 3 multi-node DST and metamorphic PBT gates, TLS, RBAC/RLS, Kubernetes deployment, and FDB 8.0 backup/restore (`fdbbackup`/`fdbrestore` + `range_digest` verification).

### Phased Definition of Done

| Phase | Target | Concrete Verification Gate |
|---|---|---|
| **Phase 0 (Prototype)** | Prove the stack end to end (Milestone P) | `psql` creates a table, inserts and selects a row through Blood, `libpg_query` and a real FDB 8.0.1 cluster; the four risk questions in Milestone P have written answers. |
| **Phase 1 (MVP)** | Core OLTP SQL + Partition-Tolerant Distributed Core (Milestones 0–7) | 1. **Automatic failover & partition tolerance:** Multi-node Blood DST (`Tasks.Deterministic` + `SimClock` + `SimNet` + `SimKvStore` + `std.Tape` fault shrinking) passes strict-serializability history checks across asymmetric partitions, blackholes, clock skew, and `commit_unknown_result`; `pkg/verify` proves session and marker-vs-GC state machines; real-cluster Jepsen-style fault suite survives coordinator/storage/log/SQL-node kills and network splits with zero lost acknowledged commits and zero duplicate writes.<br>2. **Zero manual shard keys:** Unmodified schemas load without distribution clauses and spread across ≥3 FDB storage servers.<br>3. **Online rebalancing:** Adding/excluding FDB storage processes under active load moves data automatically with nothing worse than retryable errors.<br>4. **Tier A Postgres compatibility:** 100% of Tier A passes serially and in parallel (order-aware mode) with frozen expected files and an empty or owner-approved ledger, and the owner's share of the [core statements](testing.md#the-core-statements) passes; full-suite scoreboard tracked on every commit.<br>5. **Ubiquitous PBT:** Codec order/round-trip, algebraic hash/equality coherence, wire text-vs-binary, stateful `SimKvStore` ↔ FDB 8.0 conformance, metamorphic planner equivalence, and shrunk differential SQL fuzzing all pass in CI. |
| **Phase 2 (Scale, Native FDB Client & Full-Stack DST)** | Online DDL, Write-Hotspot Scaling, Pure-Blood FDB 8.0 Wire Client & `fdbserver` Simulation (Milestones 8–10) | 1. F1 online schema state machine (`pkg/verify` + multi-node DST) backfills indexes/constraints on live multi-GB tables under concurrent writes and partitions with zero corruption.<br>2. Hot-range detector + hash-salted indexes sustain horizontal write scaling on sequential-PK workloads.<br>3. Pure-Blood FDB 8.0 wire client (`tenax-fdb-wire`) passes RPC framing PBT, stateful differential conformance PBT against `tenax-fdb-ffi` (`libfdb_c` 8.0.1), `SimNet` TCP-level DST, and the full Milestone 4 real-cluster Jepsen partition suite.<br>4. Full-stack `fdbserver` 8.0 C++20 simulator bridge executes Tenax workloads directly under FDB's Buggify fault injector with zero invariant violations. |
| **Phase 3 (v1.0)** | Near-100% Logical Postgres Compatibility & Production Readiness (Milestones 11–14) | 1. **Tier A + Tier B pass gate:** 100% of logical PostgreSQL regression tests pass (order-aware mode), covering `PL/pgSQL`, triggers, window functions, arrays, `JSONB`, GIN indexes, ICU collations, declarative partitioning, views, and RBAC/RLS.<br>2. Cost-based planner + statistics active, verified by metamorphic planner PBT (`SeqScan ≡ IndexScan ≡ CostPlan`).<br>3. Phase 3 multi-node DST passes for GIN online backfill, `PL/pgSQL` `EXCEPTION` blocks under conflicts and `commit_unknown_result`, and `ATTACH`/`DETACH PARTITION`.<br>4. Production operations verified: TLS, roles/RBAC/RLS, Kubernetes deployment, FDB 8.0 backup/restore + `range_digest` verification, and v1.0 soak certification across Blood DST, `fdbserver` simulation, and real-cluster Jepsen chaos. |

### Explicit Non-Goals & Deferrals

* **Permanently excluded (Tier C — PostgreSQL physical storage internals):** Heap tuple identifiers (`ctid`), physical `VACUUM` page counts and visibility-map internals, tablespaces, replica identity, two-phase commit (`PREPARE TRANSACTION`), lock-wait isolation tests, and matching PostgreSQL `EXPLAIN` plan text.
* **Explicitly out of scope (Scope 3):** Rewriting `fdbserver` itself (consensus, TLogs, data distributor, on-disk storage engine) in Blood. Tenax builds on real FoundationDB 8.0.1+ storage clusters.
* **Explicit v1.0 transaction boundaries (addressed after v1.0, see [future/long-transactions.md](future/long-transactions.md)):** Interactive transactions over 5 seconds whose data others change meanwhile, transactions over the 10 MB cap, and lock-waiting `READ COMMITTED` / `SELECT ... FOR UPDATE` / `NOWAIT` / `SKIP LOCKED` semantics.
* **Deferred post-v1.0:** `GiST`, `SP-GiST`, and `BRIN` index families; `LISTEN/NOTIFY` (FDB watches or native CDC) and logical replication (native CDC, still experimental in FDB 8.0); built-in versions of 20 popular extensions ([future/extensions.md](future/extensions.md)).
* **Not planned:** loading C extension modules, and very large extensions such as PostGIS, TimescaleDB and Citus.

---

## Phase 0: Prototype

### Milestone P: End-to-End Prototype (throwaway)

Build the smallest thing that answers the riskiest questions, before Milestone 0. It lives in `prototype/`, is exempt from the PBT and DST rule, and is deleted when Milestone 0 starts. Only what it taught us is kept.

Scope: `psql` connects without a password, then runs `CREATE TABLE` with an integer primary key and a text column, `INSERT` of one row, and `SELECT` of that row by key, against a real FDB 8.0.1 cluster in Docker.

Questions it must answer in `docs/decisions/`:
1. **FDB callbacks:** `libfdb_c` completes futures by calling back on its own network thread. Can Blood's task runtime wait on them safely and efficiently? If a callback from a foreign thread is unsafe, compare a small C shim (a completion queue plus an `eventfd`) with blocking waits.
2. **Parser linking:** Can `libpg_query` 18.1.0 be built and linked through a Blood package, and can its parse tree be converted without unsafe code outside the FFI package?
3. **Simulation speed:** How many simulated transactions per second does the interpreter manage with 3 SQL nodes and a minimal `SimKvStore`? This sets every DST seed budget.
4. **`fdbserver` simulator bridge (paper study plus a minimal build):** Can Blood code compiled as a static library run inside FDB's single-threaded simulator at all? This decides how Milestone 10 is built.

Answers: all four are yes, with limits. They are in [ADR-0001](decisions/0001-fdb-callbacks.md), [ADR-0002](decisions/0002-parser-linking.md), [ADR-0003](decisions/0003-simulation-speed.md) and [ADR-0004](decisions/0004-fdbserver-simulator-bridge.md), and the other documents already take them into account. The code is in the Git history at commit `2c4d284`.

**Exit criteria:**
* [x] The `psql` session above works against real FDB, including after restarting the SQL node.
* [x] All four questions are answered with evidence. Any blocker without a workaround has gone to the owner.
* [x] The owner has approved starting Milestone 0.

---

## Phase 1: MVP (Milestones 0–7)

Phase 1 delivers a rock-solid, partition-tested, horizontally scalable OLTP SQL engine passing 100% of Tier A PostgreSQL tests. **Nothing in Phase 1 depends on Tier B features**, except what the audits found: the needs of [`test_setup`](audit/tier-a-dependencies.md#what-test_setup-needs), and what real applications need, in Milestone 5.

### Milestone 0: Workspace, Oracle Harness & Dependency Audit

Build the measurement harness and uncover hidden test-suite prerequisites before writing engine code.

* Initialize the `tenax` Blood workspace ([architecture.md](architecture.md#packages)), formatting/lint checks, and CI pipelines ([workflow.md](workflow.md#ci)).
* Audit the SQL that Gitea and Keycloak run (from their source and a statement log against vanilla PostgreSQL 18) and confirm they need no Tier B feature. If one does, propose a replacement to the owner before Milestone 7 depends on it.
* Stand up Docker Compose: multi-process FDB 8.0.1+ cluster, vanilla PostgreSQL 18 oracle container, and `tenax-server` slot.
* Vendor PostgreSQL 18's `src/test/regress` (`sql/`, `expected/`, `data/`, `parallel_schedule`) into `third_party/postgres-regress/` with a CI-enforced SHA-256 checksum manifest.
* Build the `tenax-testkit` regression runner (invoking pinned `psql`, diffing in strict and order-aware modes, emitting a per-file/per-statement scoreboard artifact).
* **Mandatory Dependency Audit:** Parse `test_setup.sql` and every Tier A test file to catalog every hidden syntax or feature dependency (such as `TEMP` tables, no-op `VACUUM`/`ANALYZE`, `CREATE FUNCTION` C helpers, or minimal array/inheritance constructs) and record the exact Tier A/B/C split in `testkit/tiers.toml`.

**Exit criteria:**
* [x] Regression runner reports 100% pass rate against the vanilla PostgreSQL 18 oracle.
* [x] CI fails immediately if any file under `third_party/postgres-regress/` is modified.
* [x] `testkit/tiers.toml` and `docs/audit/tier-a-dependencies.md` are committed and owner-approved.
* [x] Scoreboard artifact publishes on every commit.

### Milestone 1: Wire Protocol, Sessions, Wire PBT & `pkg/verify`

* Implement PostgreSQL v3 wire protocol natively in `tenax-wire`: startup with protocol 3.0 and 3.2 and `NegotiateProtocolVersion`, the answer `N` to a request for encryption, parameter status, trust and SCRAM-SHA-256 authentication, simple query, extended query (`Parse`, `Bind`, `Describe`, `Execute` with a row limit, `Close`, `Flush`, `Sync`), `Terminate`, and cancel requests with a process number that names the server ([ADR-0064](decisions/0064-a-cancel-finds-its-server.md)).
* Write the session as one plain function without sockets, storage or clock, and check it against its model ([ADR-0070](decisions/0070-the-session-is-a-plain-function.md)).
* The message writer holds an answer back in a buffer with a limit, and knows whether a byte of it has been sent ([ADR-0065](decisions/0065-nothing-sent-means-no-byte-left.md)). Writing to a client never blocks a task ([ADR-0066](decisions/0066-slow-clients-hold-memory-not-threads.md)).
* The limits [before login](foundationdb.md#before-login), and the log line [without SQL](foundationdb.md#overload).
* Watch idle connections from a few tasks with `std.sys.Poll`, and give a connection a task of its own only while it runs a statement ([ADR-0001](decisions/0001-fdb-callbacks.md)).
* One limited queue for statements, with the error codes and the health check of [foundationdb.md](foundationdb.md#overload) ([ADR-0053](decisions/0053-bounded-statement-queue.md)). There is no storage yet, so the tests use statements that are slow on purpose.
* Implement the PostgreSQL session transaction state machine (`Idle`, `InTransaction`, `FailedTransaction`).
* Implement the GUC settings registry (`SET`/`SHOW`/`RESET`), accepting unknown planner/storage GUCs from the regression suite as stored no-ops.
* Support constant evaluation: `SELECT 1`, `SELECT version()`, `SHOW server_version`, `SHOW TRANSACTION ISOLATION LEVEL`.
* Build `pkg/verify` exhaustive state-space checks for the session state machine and `std.Tape`-driven PBT for wire message framing, arbitrary TCP chunk fragmentation, pipelining, and cancel races.
* Build a runner in `testkit` for wire scripts: messages to send, and the replies recorded from PostgreSQL 18. It compares every field except process numbers, secret keys and object numbers. The first scripts are 39 of the 43 of CockroachDB ([CockroachDB's code](choices.md#code-from-cockroachdb)), with all replies recorded anew. The other four test only what CockroachDB or PostGIS has.

**Exit criteria:**
* [x] `psql`, `libpq`, JDBC, `psycopg`, and `tokio-postgres` connect and execute simple and extended queries.
* [x] Through JDBC, a new connection reports the isolation level `READ COMMITTED`, and after a change the level that was set. Keycloak [refuses to start](https://github.com/keycloak/keycloak/blob/ce60841c614732531770409d53d214b48e085335/quarkus/runtime/src/main/java/org/keycloak/quarkus/runtime/storage/database/jpa/QuarkusJpaConnectionProviderFactory.java) on any other answer than `READ COMMITTED`.
* [x] With 5,000 idle connections open, new clients still connect and get answers.
* [x] With far more statements than the server can run, the rate of finished statements stays level, the rest get `53000` quickly, and `COMMIT` is never refused.
* [x] With 1,000 clients that send a query and never read the answer, other clients still get theirs, and the server closes the idle ones.
* [x] `pkg/verify` proves the session state machine has zero invalid transitions or deadlocks. A cancel that arrives at the wrong server, late or twice never disturbs another session or an idle one.
* [ ] Every step of the session model exists as a wire script. PostgreSQL 18, the model and Tenax give the same answers. The steps with a failing `COMMIT` need the deferred foreign keys of Milestone 5.
* [x] Generated broken, hostile and out-of-turn messages never crash the server, never reserve memory by an unchecked length, and always end in an answer or a closed connection. 5,000 unfinished logins do not disturb clients that are logged in.
* [x] `std.Tape` wire-framing & fragmentation PBT passes with shrinking to `bt1_` replay tokens verified.
* [x] The wire scripts that need only constant queries pass. The runner reports 100% against PostgreSQL 18, and fails on a script with one changed field.

### Milestone 2: Storage Foundation, Catalog Bootstrap & Multi-Node Blood DST Core

* Implement the `KvStore` capability, `tenax-fdb-ffi` (FDB 8.0.1+, API version 800), and deterministic fault-injecting `SimKvStore` enforcing exact FDB limits (5s lifetime, 10 MB write size, 10 kB key, 100 kB value) plus injectable conflicts, timeouts, ambiguous commits (including ones that land after the client saw the error, [ADR-0021](decisions/0021-commit-marker-and-fence.md)), asymmetric network partitions, and clock skew. The limits are parameters, because a simulated seed cannot hold a transaction near 10 MB ([ADR-0003](decisions/0003-simulation-speed.md)).
* `KvStore` lets a caller start several reads before waiting for any. The caller waits for all of them in one place, gets each answer with the tag it gave, and can cancel ([ADR-0057](decisions/0057-one-read-queue-per-statement.md)). `begin` fetches the read version, so SQL's `BEGIN` does not call it yet ([ADR-0044](decisions/0044-view-at-first-statement.md)). Every transaction gets a timeout (FDB sets none by default), and a wait slot is reused only after its callback has come ([ADR-0001](decisions/0001-fdb-callbacks.md)).
* Build the `@budget`-gated order-preserving key codec ([ADR-0012](decisions/0012-key-encoding.md)), versioned row codec with chunking of large rows ([ADR-0013](decisions/0013-row-encoding.md), [ADR-0067](decisions/0067-rows-hold-every-column.md)), and random 128-bit keyless row ID generator ([ADR-0010](decisions/0010-rows-by-primary-key.md)).
* Store the key layout of every table and index in the catalog, and build all keys and ranges from it in one place ([ADR-0059](decisions/0059-key-layout-from-the-catalog.md)).
* Build `tenax-txn` with `linear` transaction handles, write buffer ([visibility by command number](decisions/0062-checks-see-the-latest-write.md), merged range scans, savepoint stack), shard-prefixed commit markers, and fail-closed `m_gc_watermark` sweeper + `linear CommitUnknownToken` recovery logic ([ADR-0020](decisions/0020-write-buffer.md), [ADR-0021](decisions/0021-commit-marker-and-fence.md)).
* `tenax-txn` records everything a transaction reads, also when it only reads. `KvStore` can start a transaction at a given read version, and returns the version of a commit. `SimKvStore` sometimes gives several transactions the same commit version, as FoundationDB does ([ADR-0061](decisions/0061-renew-the-snapshot.md)).
* Pass a cancel request on to the server that owns the session, through a mailbox key and a watch, with a limit ([ADR-0064](decisions/0064-a-cancel-finds-its-server.md)).
* Bootstrap `pg_catalog` from PostgreSQL 18 `*.dat` files ([ADR-0008](decisions/0008-postgresql-catalog-data.md)), implement `\xff/metadataVersion` cache validation that reloads only changed objects ([ADR-0055](decisions/0055-reload-only-changed-objects.md)), per-object schema and name key fencing, and transaction-local catalog overlays ([ADR-0023](decisions/0023-catalog-in-foundationdb.md), [ADR-0024](decisions/0024-schema-changes-abort-only-users.md)), and expose `pg_catalog` tables to plain `SELECT`.
* Wire **multi-node Blood DST**: spin up 3–5 simulated stateless `tenax-server` instances under `Tasks.Deterministic` + `SimClock` + `SimNet` + `SimKvStore`, with workloads, fault schedules and the order of store operations and messages drawn from `std.Tape` ([ADR-0063](decisions/0063-the-tape-orders-the-simulation.md)), checked by [replaying the commits in FoundationDB's order](testing.md#the-history-checker) on the naive in-memory reference database.
* A test can hold one chosen `SimKvStore` operation until another has happened, and can fail the Nth commit in a chosen way. The server itself gets no switches for this: faults come in only through capabilities.
* Keep every internal size in one settings record that tests can draw ([the same tests under other settings](testing.md#the-same-tests-under-other-settings)).
* Give every stored format a version, and keep example bytes of each ([ADR-0048](decisions/0048-stored-format-versions.md)).
* Between `tenax-txn` and the catalog, in this order:
  1. Let the property tests of `blood test` draw new input in the [nightly run](workflow.md#the-nightly-run). A push keeps the fixed seeds.
  2. Move the packages into `pkg/`, with subfolders by topic in the large ones. `testkit/` stays beside it.
  3. Build **BloodArch**, a small library for rules about the structure of a Blood project, like ArchUnit for Java. It checks the boundaries between packages, folders and definitions: it compares what each package and definition really uses (`blood --json map --names` and `blood --json show --callers`) with what it may use and with the `deps` and `test_deps` of its `package.blood`, because [Blood does not check it](blood-problems.md#reported). It is a package of its own that depends on nothing of Tenax and knows nothing about it, so that it can move into its own repository later. Tenax only writes down its rules, and CI checks them on every push.

**Exit criteria:**
* [ ] CI fails if the allowed use list and the real uses differ in either direction, if packages depend on each other in a circle, if a package other than the [three allowed ones](decisions/0042-three-ffi-packages.md) declares FFI, if a `package.blood` and the uses of its package differ in either direction, or if a limited name is used outside its allowed users ([the list](architecture.md#packages)). Each is shown once with a deliberately bad change. BloodArch itself uses no package of Tenax, and one of the rules says so.
* [ ] Every property test and simulation gets a new seed each night, except those that repeat one known failure. The log shows the seed, and the same seed gives the same input again. Shown once with a planted bug that the fixed seeds miss and a nightly run finds.
* [x] Codec PBT passes for key-codec order preservation (all Phase 1 types, `ASC`/`DESC`, `NULLS FIRST`/`LAST`, `numeric`), row-codec round-trips, chunked large rows, and `@budget(max_heap_allocs: 0, max_buffer_copies: 0)`. Values that are equal but look different, such as `1.0` and `1.00`, come back from a primary key column as they were stored. The key of one row is never the beginning of another row's key, and Tenax's own [size limits](storage.md#key-and-row-encoding) hold with room to spare.
* [x] **Stateful `SimKvStore` ↔ FDB 8.0 conformance PBT** passes across randomized `std.Tape` operation sequences (reads, range scans, writes, clears, conflict ranges, concurrent commits). It includes invalid requests, also ones that break two rules at once, and both give the same error code. A [complete table](testing.md#simulation-generated-input-and-model-checking) of all combinations with no, one and two broken rules passes too, and after each step both hold the same data. Both report which ranges caused a conflict.
* [x] Every order of two transactions with up to two operations each, over two keys and one range, gives a result that fits the order of the commits, also with a renewed snapshot in between. From Milestone 3 on, the same runs with SQL statements.
* [x] Deleting or shrinking a large row clears exactly the keys of its chunks, and no range.
* [ ] **Stateful transaction/savepoint model PBT** passes comparing `tenax-txn` + write buffer against a naive in-memory reference database. It includes DDL that is undone by `ROLLBACK TO SAVEPOINT`, and fails when rolling back also forgets what was read ([ADR-0020](decisions/0020-write-buffer.md)). It also fails when a unique check does not see the writes of its own statement.
* [x] `pkg/verify` proves [renewing the snapshot](transactions.md#renewing-the-snapshot), and fails for each mistake that the [evidence of ADR-0061](decisions/evidence/0061-renew-the-snapshot.md) lists.
* [ ] All keys of one database are copied under a new prefix, and both databases give the same answers ([ADR-0069](decisions/0069-one-database-can-be-restored.md)).
* [x] A planted bug that needs one certain order of two commits shrinks to two transactions, and its replay token repeats it in a fresh process.
* [ ] A simulation campaign fails if one of its [goals](testing.md#simulation-generated-input-and-model-checking) was never reached, and every surviving session still works after the faults stop. It also fails if a [rare outcome](testing.md#simulation-generated-input-and-model-checking) such as `08007` appears without a cause. Both are shown once with a bug built in on purpose.
* [x] `pkg/verify` proves the marker, fence and GC protocol ([ADR-0021](decisions/0021-commit-marker-and-fence.md)) never violates linearizability under arbitrary partition durations, **including an original commit that lands at any point during or after resolution**. Removing the fence from the model must make this check fail.
* [x] `pkg/verify` proves the foreign key protocol of [ADR-0047](decisions/0047-foreign-key-reference-key.md) and [ADR-0072](decisions/0072-children-key.md): no order of steps leaves a child without its parent, a change to a parent's other columns aborts nobody, and a change to the children of one parent does not abort the deletion of another. Removing any one of the conflict ranges from the model must make this check fail.
* [ ] The history checker finds each of these when it is built in on purpose: a lost write, a write applied twice, a read from the wrong version, a store that ignores read conflicts, a scan that records only the rows it returned as read instead of the whole range, and a transaction that misses a commit which finished before it began.
* [x] Every FoundationDB error code is classified as "did not commit" or "unknown". A test goes through all of them, and an unlisted code counts as unknown.
* [ ] A server refuses to read or write a stored format it does not know, and raising the cluster's format version aborts the writes of a server that has not noticed ([ADR-0048](decisions/0048-stored-format-versions.md)).
* [ ] Multi-node Blood DST passes on marker recovery vs. GC watermark races (verifying fail-closed `08007` whenever `txn_epoch <= gc_watermark`) and concurrent DDL/DML fencing via schema and name keys: DDL aborts every write transaction that used the object or name, and no transaction that did not. A transaction that began before a schema change sees the old catalog together with the old data, also on the server that made the change ([ADR-0054](decisions/0054-transaction-keeps-its-catalog.md)).
* [ ] After every schema change in the simulation, the updated catalog cache equals a freshly loaded one.
* [ ] Random schema changes that depend on each other run at the same time in the simulation, and no catalog entry ever points to an object that does not exist. The check fails when `DROP` reads its dependents from the cache ([ADR-0056](decisions/0056-drop-reads-its-dependents.md)).
* [ ] `SELECT typname FROM pg_type` and `SELECT proname FROM pg_proc` return exact bootstrap data.

### Milestone 3: Core SQL, Transactions, Algebraic PBT & `COPY`

* Implement `tenax-binder` with PostgreSQL catalog-driven overload resolution and implicit coercions.
* Implement Phase 1 scalar types (`bool`, `int2`, `int4`, `int8`, `float4`, `float8`, `numeric`, `text`, `varchar`, `char(n)`, `name`, `bytea`, `date`, `time`, `timestamp`, `timestamptz`, `interval`, `uuid`, `oid`, `reg*`) and core Tier A built-in OIDs.
* Implement DDL (`CREATE`/`ALTER`/`DROP TABLE`, `SCHEMA`, `DATABASE`, `TEMP TABLE` per M0 audit, no-op `VACUUM`/`ANALYZE` if required by M0 audit) and DML (`INSERT`, `UPDATE`, `DELETE`, `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`, `RETURNING`, `TRUNCATE`).
* Implement PK point lookups, PK range scans, and full table scans via closed-enum Volcano operators over `std.mem.Arena`. They read through the [read queue](execution.md#the-read-queue), and memory is reserved from the server's [budget](foundationdb.md#overload). The budget covers the parser too, whose memory [has no limit](server.md#limits) before.
* Implement full transaction lifecycle (`BEGIN`/`COMMIT`/`ROLLBACK`, savepoints, error-aborts-transaction, implicit-statement auto-retry, `commit_unknown_result` resolution).
* Use the [renewal of snapshots](transactions.md#renewing-the-snapshot) for SQL sessions ([ADR-0061](decisions/0061-renew-the-snapshot.md)). `tenax-txn` has it since Milestone 2.
* Decide with the owner what happens when a transaction that only reads has recorded too much. Until then it fails with `54000` at the [limit of 9,000,000 bytes](transactions.md#limits-and-copy), which is about 100,000 rows with a 32-byte key, read one by one. The alternative is to merge recorded ranges, which needs less space but can cause needless `40001` errors.
* Read results ahead of slow clients, and pause without a thread ([ADR-0066](decisions/0066-slow-clients-hold-memory-not-threads.md)).
* Replay [generated SQL](testing.md#generated-sql) of several sessions on PostgreSQL in the order of the commits ([ADR-0068](decisions/0068-replay-sql-histories-on-postgresql.md)). It grows with every feature.
* Implement `COPY FROM`/`TO` (`STDIN`/`STDOUT` and server-side files) as specified in [transactions.md](transactions.md#limits-and-copy): all-or-nothing by default, chunked only with `tenax.copy_chunked` or `CHUNKED true`.
* Implement row-locking clauses as conflict ranges, with `0A000` for `NOWAIT` and `SKIP LOCKED`, and the setting `tenax.skip_locked` ([ADR-0016](decisions/0016-row-locks-conflict.md), [ADR-0046](decisions/0046-skip-locked-opt-in.md)).
* Adopt YugabyteDB's `ddl_savepoint_toggle` as the first of the [borrowed scenarios](testing.md#borrowed-scenarios).
* Teach `testkit` the stricter rule for Tenax in [isolation tests](testing.md#isolation-tests) ([ADR-0060](decisions/0060-judge-tenax-by-commit-order.md)), and adapt the specs of [group 2](audit/isolation-specs.md#group-2-judged-by-serial-orders) that need only features built by now. `isolationtester` needs the function `pg_isolation_test_session_is_blocked`.
* Implement native Blood equivalents for the regression suite's C helper functions declared in `test_setup.sql`, resolved by symbol name.
* Join the audit with the scoreboard in `testkit`, so that every run also reports the [core statements](testing.md#the-core-statements), per file and in total.
* Build the first four rules of [climbing with agents](testing.md#climbing-with-agents) into `testkit` and CI: the ranked list of what to fix next, no statement goes backwards, nightly queries nobody has seen, and counting work instead of time.

**Exit criteria:**
* [ ] `test_setup.sql` runs cleanly against Tenax.
* [ ] The Tier A tests `boolean`, `int2`, `int4`, `int8`, `varchar` and `char` pass in order-aware mode.
* [ ] In `text`, `insert` and `select`, every core statement passes that needs only features built by now, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [ ] **Algebraic type PBT** passes for all Phase 1 types: reflexivity, symmetry, transitivity, and strict hash/equality coherence (`a = b ⇒ hash(a) == hash(b)`, including `1.0::numeric = 1.00::numeric`, `-0.0 = 0.0`, `char(n)` padding).
* [ ] **Wire text-vs-binary PBT** passes for all Phase 1 types against PostgreSQL 18.
* [ ] **`std.Tape`-shrunk differential expression fuzzing** against the PostgreSQL 18 oracle passes for the fixed CI seed budget.
* [ ] Generated expressions that mix untyped literals, numbers and text, in operators, comparisons, `IN` and set operations, give the same type, result or error as PostgreSQL 18. The first cases are examples E1 to E13 of [Ye and others, 2026](https://i.cs.hku.hk/~bruno/papers/toplas26.pdf), such as `'1.1' + 1`, which is an error, and `'1.1' + 1.1`, which is not. Set operations join in Milestone 5.
* [ ] CI fails on a change that breaks one passing statement while fixing others, and on one that adds needless trips to FoundationDB. Both are shown once with a deliberately bad change.
* [ ] The scoreboard shows what to fix next, and the nightly rate on newly generated queries.
* [ ] A statement that reads many rows waits in one task only, `LIMIT 1` starts only a few reads, and answers in any order give the same result ([ADR-0057](decisions/0057-one-read-queue-per-statement.md)).
* [ ] `COPY` tests pass: a default `COPY` over 10 MB writes nothing and names both opt-ins; a chunked one loads fully; a chunked one that fails partway reports exactly the rows that were committed; chunked inside an explicit transaction is rejected.
* [ ] Two transactions that `SELECT ... FOR UPDATE` the same row never both commit.
* [ ] Transactions that touch unrelated rows never conflict, for every kind of plan that exists by now.
* [ ] In tests, every `40001` from a conflict names the table or index that was hit, and the commit that wrote there ([isolation tests](testing.md#isolation-tests)). The check fails when a statement records a range it did not need.
* [ ] Constant expressions that fail give the same error or result as PostgreSQL 18, also in a branch of `CASE` that is never taken ([ADR-0073](decisions/0073-the-planner-causes-no-errors.md)).
* [ ] On a real cluster, a transaction that stays open for 30 seconds commits when nobody changed what it read, and gets `40001` when somebody did. The simulation finds a wrong result when a transaction continues at the helper's own version, and when a row read during the helper is kept without a check.
* [ ] After the renewal of a writing transaction has failed, every statement that touches data fails with `40001`, and so does `COMMIT`, also after `ROLLBACK TO SAVEPOINT`. PostgreSQL 18 answers the same in the [scenario of ADR-0071](decisions/0071-a-lost-snapshot-stays-lost.md).
* [ ] A result that fits into the buffer reaches a client that reads for longer than five seconds. A larger one arrives completely or ends with an error, also when it is fetched in portions.
* [ ] All 14 Hermitage scenarios pass on Tenax at every isolation level under the stricter rule, and so do the adapted specs of group 2. The specs of [group 1](audit/isolation-specs.md#group-1-true-as-it-is) print PostgreSQL's text. Both as far as their features are built. The rule fails on a stale read and on a conflict without a reason, each built in on purpose.
* [ ] `SKIP LOCKED` is an error by default. With `tenax.skip_locked = for_update`, workers that take jobs from one queue under faults never both commit the same job, and every job is done in the end. Workers that took different jobs both commit.
* [ ] A batch of writes that hits a conflict applies completely or not at all, whether it is sent as one simple query or as a pipeline before one `Sync`. The test fails when automatic retry is allowed for the last statement alone.
* [ ] The Tier A files that pass also pass with the smallest internal sizes, and with every autocommit statement forced to retry once. A test covers each rule of the [automatic retry](transactions.md#automatic-retry). A write with `RETURNING` is repeated while its answer fits into the buffer, and never after a byte has been sent.

### Milestone 4: Partition Tolerance, Failover & Rebalancing Proof (DST + Real Cluster)

Executed early so distributed failure semantics are hardened before complex relational execution lands.

* **Multi-node Blood DST partition gate:** Run bank-transfer (conservation of balance), append-only linearizability (every acknowledged write readable; zero unacknowledged duplicates), unique-constraint, and concurrent-DDL workloads across 3–5 simulated Tenax nodes under `std.Tape`-driven asymmetric partitions, blackholes, coordinator/storage latency spikes, clock skew, `commit_unknown_result` storms, and SQL-node crashes, verified by a strict-serializability checker with automatic shrinking to `bt1_` replay tokens.
* **Real-cluster Jepsen-style chaos harness (`tenax-testkit`):** Deploy a replicated multi-process FDB 8.0.1+ cluster (double/triple redundancy, 3+ coordinators, 5+ storage servers, [RocksDB engine](choices.md#rocksdb-for-fault-tests-and-benchmarks)) and 3 stateless `tenax-server` nodes behind a TCP load balancer in Docker Compose. Inject real network partitions (`iptables`/`tc`/netns):
  * Minority vs. majority FDB coordinator splits (verify quorum keeps serving; minority fails closed; zero split-brain).
  * Asymmetric SQL-node ↔ FDB partitions and packet blackholes mid-commit (verify `commit_unknown_result` marker + `08007` fail-closed behavior).
  * Process kills (`SIGKILL`) and freezes (`SIGSTOP`/`SIGCONT`) on FDB storage servers, TLogs, coordinators, and SQL nodes.
* **Locality & rebalancing proof:** Build the `tenax-server` locality report command showing per-table/per-index FDB shard distribution and hot ranges; run live scale-out (add storage processes) and scale-in (exclude storage processes) under continuous load.
* **Benchmark runner (`docs/BENCHMARKS.md`):** Pin the tools and build the `tenax-testkit` runner (start cluster, load, run, check, write one result file). First workloads: KV and YCSB. Record results; do not tune for them.

**Exit criteria:**
* [ ] Multi-node Blood DST partition gate passes across the fixed CI seed suite (plus an extended nightly randomized seed budget) with zero strict-serializability violations.
* [ ] Real-cluster Jepsen-style partition and fault schedule holds all invariants across minority/majority splits, asymmetric blackholes, and process kills.
* [ ] After each fault run and each move of data, FoundationDB's own consistency check (the `consistencycheck` role of `fdbserver`) runs to the end and finds nothing. So a wrong result can be blamed on the right program.
* [ ] For every kind of FoundationDB process that is killed, the test records how long clients are stuck, from the last commit before to the first one after. The defaults for waiting in the queue and for repeating are longer than the usual pause. One user [measured about five seconds](https://forums.foundationdb.org/t/5077), although the recovery itself took less than half a second.
* [ ] FoundationDB is frozen for a short time while more work arrives than the servers can do. Afterwards the rate of finished statements returns to what it was, without help. A commit that was cancelled after it was sent never gets `57014` ([ADR-0053](decisions/0053-bounded-statement-queue.md)).
* [ ] Statements are cancelled through the load balancer, and each one ends early, whichever server the request reaches.
* [ ] Killing a SQL node drops only its own sockets; other SQL nodes continue uninterrupted.
* [ ] Unmodified schemas (zero manual shard keys) spread across ≥3 FDB storage servers in the locality report.
* [ ] Live storage-node addition and exclusion complete under load with only retryable client errors.
* [ ] KV and YCSB run to completion against the 3 SQL nodes, on the RocksDB engine and on `ssd`, with result files committed.
* [ ] [Large runs without faults](testing.md#simulation-generated-input-and-model-checking) load several gigabytes, go just below and just above every limit, and split ranges on the way. Everything that was acknowledged is read back unchanged.

### Milestone 5: Relational Breadth & Metamorphic Planner PBT

* Secondary and unique B-tree indexes (composite, expression, partial, `INCLUDE` covering columns), transactionally maintained in the same FDB transaction as row writes; planner index selection and index-only scans.
* `CHECK` and `FOREIGN KEY` constraints with referential actions (`CASCADE`, `SET NULL`, `SET DEFAULT`, `RESTRICT`), and foreign keys that are checked at `COMMIT` (`DEFERRABLE`, `SET CONSTRAINTS`, [deferrable foreign keys](choices.md#deferrable-foreign-keys-in-phase-1)).
* Joins (nested loop, index nested loop that looks up many rows at once through the [read queue](execution.md#the-read-queue), hash join, merge join), `GROUP BY`, aggregates, `HAVING`, `DISTINCT`, set operations (`UNION`/`INTERSECT`/`EXCEPT`), scalar and correlated subqueries, CTEs (`WITH` and `WITH RECURSIVE`), `INSERT ... ON CONFLICT`.
* Epoch-fenced sequences ([ADR-0022](decisions/0022-sequence-blocks.md)), `SERIAL`/`IDENTITY` columns, simple views, `PREPARE`/`EXECUTE`, planned again when [an object they use has changed](catalog.md#the-catalog-and-its-cache).
* `psql` meta-commands (`\d`, `\dt`, `\di`, `\d <table>`) and the `pg_catalog` helper functions they depend on (`pg_get_expr`, `format_type`, `pg_get_indexdef`, etc.).
* **A small part of arrays, and `row_number()`,** because Keycloak, Gitea, the JDBC driver and `\d <table>` need them ([audit](audit/application-sql.md#1-a-small-part-of-arrays)):
  * array values of the Phase 1 types as constants, parameters and results, in text and binary form;
  * `= ANY (array)` and `<> ALL (array)`, with an index used for `= ANY`;
  * reading one element with a subscript, `ARRAY(SELECT ...)`, `array_to_string`, `array_upper`, `current_schemas` and `information_schema._pg_expandarray`;
  * `row_number()` with `PARTITION BY` and `ORDER BY`.

  Array columns in users' tables, slices, changing single elements and everything else about arrays and window functions stay in Phase 3.
* **More that real applications need** ([seven more applications](choices.md#seven-more-applications), [stored JSON](choices.md#stored-json-in-phase-1)): `json` and `jsonb` columns that are stored and read back, without operators and functions; `COMMENT`; `DISCARD ALL`; `array_agg`, `array_position` and `generate_subscripts`.
* Adopt the [borrowed scenarios](testing.md#borrowed-scenarios) that need indexes and constraints: CockroachDB's eight files, and YugabyteDB's `ddl_txn_indices`, `ddl_txn_isolation` and `ddl_txn_fk`.
* Adopt three of YugabyteDB's isolation specs, in which two sessions try to break a rule together: `fk-relationship`, `check-constraint-locking` and `fk_triggers_use_latest_snapshot`. In the last one, 16 of 37 permutations defer constraints.
* Adapt the remaining isolation specs of [group 2](audit/isolation-specs.md#group-2-judged-by-serial-orders) for which Phase 1 is enough, and propose a rule to the owner for the four of [group 3](audit/isolation-specs.md#group-3-table-changes).
* The data checker that runs after every test, and the replay of statements recorded from real applications ([climbing with agents](testing.md#climbing-with-agents)). Record them between the application and PostgreSQL, as messages in the format of the wire scripts, because a server log has no parameters and no results. Which recordings may be committed is in [recordings count as code](choices.md#recordings-count-as-code).

**Exit criteria:**
* [ ] In the core files about joins, aggregates, subqueries, set operations, constraints, B-tree indexes and sequences, every core statement passes in order-aware mode, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [ ] The JDBC driver's metadata calls (`getTables`, `getColumns`, `getPrimaryKeys`, `getIndexInfo`) and `\d <table>` return the same as on PostgreSQL 18.
* [ ] **Metamorphic planner PBT** passes: `SeqScan(Q) ≡ IndexScan(Q) ≡ IndexOnlyScan(Q)` plus SQLancer-style **TLP** (Ternary Logic Partitioning) and **NoREC** properties across `std.Tape`-generated schemas and queries. The generated data holds values that are equal but look different, and results are compared as text.
* [ ] For a fixed list of query shapes, a test states how many keys Tenax may read: equality on the first columns, equality and one range, `IN` and `= ANY`, `OR` over two indexes, `ORDER BY ... LIMIT` forwards and backwards, `(a, b) < ($1, $2)`, `LIKE 'abc%'`, `lower(x) = $1`, `IS NULL`, a partial index, and a filter that may be switched off with `NULL`. Whichever plan is chosen, a change that would alter the answer causes a conflict.
* [ ] Generated statements that insert, move and delete several related rows at once give the same rows and the same first error as PostgreSQL 18. They include the same key twice, `ON CONFLICT`, several changes in one `WITH`, and cascades that meet in one row.
* [ ] Generated SQL of several sessions, with unique and foreign keys, cascades, `ON CONFLICT` and savepoints, agrees with its replay on PostgreSQL. The check fails when an index entry, a cascade or a conflict range is left out on purpose.
* [ ] Multi-node Blood DST + `pkg/verify` pass for concurrent `nextval`/`setval`/`ALTER SEQUENCE`, unique-index contention, and prepared-statement invalidation under concurrent DDL.
* [ ] Multi-node Blood DST passes for constraints: sessions add, move and delete parents and children, and update different columns of one `CHECK` rule, under faults. No child is ever left without its parent, no stored row breaks a `CHECK` or `NOT NULL` rule, and adding a child never fails because a parent's other columns changed. Deleting a parent never fails because children of other parents changed, also without an index on the foreign key.
* [ ] No plan fails where the [plain plan](execution.md#expressions-that-can-fail) of the same query succeeds, for generated queries whose data holds values that cannot be converted. The [fixed cases](testing.md#generated-sql) give PostgreSQL's answers. The check fails when a condition that can fail is moved below a join.
* [ ] Creating a table with a `SERIAL` or `IDENTITY` column and inserting into it works in one transaction. `nextval`, `setval`, `nextval` in one transaction gives what PostgreSQL gives, also after a rollback. Two databases never share cached sequence numbers.
* [ ] A prepared statement is planned again after `ALTER TABLE` and after `ROLLBACK TO SAVEPOINT` in the same transaction, and fails as in PostgreSQL when its columns changed.
* [ ] All borrowed scenarios pass in order-aware mode. The three isolation specs, and PostgreSQL's own of groups 1 and 2 for which Phase 1 is enough, pass under the rules of [ADR-0060](decisions/0060-judge-tenax-by-commit-order.md).
* [ ] The data checker finds an index entry that was removed, added or changed on purpose, and finds nothing after every regression file, simulation and cluster test.
* [ ] The recorded statements of Gitea, Keycloak, Temporal, Redmine and Nextcloud replay against Tenax and PostgreSQL, and the scoreboard shows the rate for each application.
* [ ] Generated statements with deferred foreign keys, savepoints and `SET CONSTRAINTS` give the same rows and errors as PostgreSQL 18. The check fails when a check that was rolled back still runs, and when one that is due is forgotten.
* [ ] Generated JSON texts, valid and invalid, give the same output or error as PostgreSQL 18 for `json` and `jsonb`, in text and binary form. Everything that computes with them is `0A000`.
* [ ] `pgbench` initializes and runs its TPC-B-like workload against a 3-node Tenax cluster.
* [ ] sysbench OLTP and the TPC-C derived workload run unmodified at small sizes on the same cluster, and the TPC-C consistency checks pass.
* [ ] The [scan and write](BENCHMARKS.md#3-workloads) workload is measured, and the owner has the share of scanning transactions that commit, next to PostgreSQL's.
* [ ] `std.Tape`-shrunk differential fuzzing extended to joins, aggregates, and subqueries runs clean against the oracle.

### Milestone 6: Tier A Regression Climb (Phase 1 Compatibility Gate)

Parallelizable agent loop (one failing Tier A file per agent, leveraging Blood's sub-second incremental verification):
1. Pick the highest-leverage failing Tier A file from the scoreboard.
2. Minimize the first failing statement and confirm exact PostgreSQL 18 oracle output.
3. Classify: missing feature, engine bug, or legitimate Tier C/ledger candidate.
4. Fix the general behavior, add a shrinking PBT or `bt1_` regression test, and rerun Tier A.

At the start, the owner sets the share of the [core statements](testing.md#the-core-statements) that must pass. The loop then covers those too.

**Exit criteria:**
* [ ] 100% of Tier A passes in order-aware mode serially and under PostgreSQL's `parallel_schedule` concurrency, with the ledger empty or owner-approved.
* [ ] The owner's share of the core statements passes in order-aware mode, and CI fails if it ever falls.
* [ ] Small deliberate changes to the engine have been tried in every package. Each one that no test noticed has led to a new test, or to a written reason why it does not matter.
* [ ] Strict-mode Tier A rate and full-suite (Tier A + B + C) pass rates publish on every commit.

### Milestone 7: Real-World Applications & Phase 1 Benchmarks

* Run every benchmark in `docs/BENCHMARKS.md` that works by now (KV, YCSB, sysbench, TPC-C derived, `pgbench`) on a 3-node cluster.
* Run the first version of the performance-under-faults benchmark (`docs/BENCHMARKS.md` Section 5): baseline, disk stalls, network failures and node restarts, on at least five FDB machines (containers are fine on the development machine), with the TPC-C consistency checks afterwards.
* Run the same benchmarks against PostgreSQL 18 and YugabyteDB on the development machine, one database at a time with the same limits. No milestone gate needs rented machines.
* Run the PostgreSQL backend test suites of Django and SQLAlchemy; triage every failure into `missing-tier-b-feature`, `optimistic-retry-app-assumption`, or `bug`.
* Deploy **Gitea** (Go) and **Keycloak** (Java), unmodified, and run end-to-end smoke suites. Install Keycloak's tables with its own SQL export (`migration-strategy=manual`), because its normal first start keeps a transaction open for about 11 seconds ([audit](audit/application-sql.md#3-the-first-start-of-keycloak)). Try the export early: it is untested.
* Run **Temporal** (core database only), **Redmine** and **Nextcloud**, unmodified, with their own tests ([seven more applications](choices.md#seven-more-applications)). Leave out what also fails on PostgreSQL.
* Restore a plain-format `pg_dump` of a Tier A schema from vanilla PostgreSQL 18 into Tenax (with chunked `COPY` enabled) and compare the contents.
* **Measure transaction lifetimes** in all these applications: how many transactions pass 1, 3 and 5 seconds, and how many fail with `40001`. PostgreSQL connections commonly sit idle inside open transactions, so many may have to [renew their snapshot](transactions.md#renewing-the-snapshot). Count how many renewals fail, and how many ranges the largest transactions record. The owner uses this data to decide whether [long transactions](future/long-transactions.md) should move earlier.
* Publish the baselines next to the CockroachDB and YugabyteDB reference numbers, explain the gaps, and propose performance targets to the owner. From here on, CI fails on a large regression against the previous commit.

**Exit criteria:**
* [ ] The first performance-under-faults run passes: TPC-C consistency checks hold, no acknowledged commit is lost, and throughput recovers after every fault without intervention.
* [ ] Baselines for every Phase 1 benchmark are published, with commands and raw output.
* [ ] ORM suite pass rates and triage reports are committed to the scoreboard.
* [ ] Gitea and Keycloak, both unmodified, pass smoke flows.
* [ ] The tests of Temporal, Redmine and Nextcloud give the same results as on PostgreSQL 18. For Temporal, its load generator finishes and no workflow fails. Each difference is explained, and the owner accepts it.
* [ ] The `pg_dump` restore matches the source.
* [ ] The owner has the transaction-lifetime report and has set performance targets.

---

## Phase 2: Scale (Milestones 8–10)

Phase 2 removes Phase 1's operational scaling cliffs, introduces the pure-Blood FDB 8.0 wire client, and upgrades deterministic simulation to include `fdbserver` 8.0's own C++20 Buggify engine.

### Milestone 8: F1 Online Schema State Machine & Resumable Backfill

* Implement the `ABSENT → DELETE_ONLY → WRITE_ONLY → PUBLIC` schema-change state machine ([ADR-0025](decisions/0025-online-schema-changes.md)) in `tenax-catalog` and `tenax-server`, verified with `pkg/verify`.
* Implement durable DDL job state under `(db, "j", job_id)` with resumable, lease-protected range backfill workers in `tenax-server` so `CREATE INDEX`, `CREATE UNIQUE INDEX`, `ADD CONSTRAINT` (validated `CHECK`/`FOREIGN KEY`), and column default/rewrite backfills work cleanly on tables far larger than 10 MB without blocking live OLTP traffic.
* Handle backfill cancellation, unique-violation abort rollback (reverting `WRITE_ONLY → DELETE_ONLY → ABSENT` and range-clearing partial index keys), and worker crash failover.

**Exit criteria:**
* [ ] `pkg/verify` proves zero state-machine safety violations across all interleavings of `ABSENT`/`DELETE_ONLY`/`WRITE_ONLY`/`PUBLIC`.
* [ ] Multi-node Blood DST (`std.Tape`-shrunk fault schedules) proves zero index-to-row divergence when `CREATE INDEX` and `ADD CONSTRAINT` run concurrently with random `INSERT`/`UPDATE`/`DELETE`, SQL-node crashes, and network partitions.
* [ ] Real-cluster test builds a unique secondary index online on a >1 GB live table under continuous writes with zero downtime and exact post-build consistency verification.
* [ ] An online index build during the TPC-C derived workload is added to the performance-under-faults benchmark, with its effect on throughput and latency published.

### Milestone 9: Horizontal Write Scaling, Incremental Catalog & Batched Maintenance DML

* Implement hot-range monitoring in `tenax-server` (combining FDB 8.0 boundary/metrics inspection with SQL-node write-rate telemetry).
* Implement **hash-salted / write-sharded indexes and primary keys** ([ADR-0011](decisions/0011-hash-buckets.md)): opt-in syntax/storage parameter plus automatic hot-range advisory/re-bucketing via Milestone 8's online schema backfill, with `N`-way parallel merge-scans in `tenax-executor` preserving `ORDER BY` semantics.
* Measure catalog reloads with 10,000 tables, and add a log of changes if reading all schema keys is too slow ([ADR-0055](decisions/0055-reload-only-changed-objects.md)).
* Add explicit batched auto-commit DML execution for bulk maintenance (`UPDATE`/`DELETE` outside explicit transactions when opted in or configured for bulk jobs), preserving strict atomicity for all explicit `BEGIN ... COMMIT` transactions.

**Exit criteria:**
* [ ] Metamorphic planner PBT passes for `HashSaltedScan(Q) ≡ SeqScan(Q)` across range predicates and `ORDER BY`.
* [ ] Sequential `SERIAL` insert benchmark demonstrates linear horizontal throughput scaling when hash-salted across storage servers compared to raw monotonic baseline.
* [ ] KV and TPC-C derived throughput is measured while adding nodes one at a time, each a container with the same CPU, memory and disk limits on the development machine, and the scaling curve is published.
* [ ] Reloading the catalog after one change passes multi-node Blood DST with <1 ms overhead on a 10,000-table schema.

### Milestone 10: Pure-Blood FDB 8.0 Wire Client (`tenax-fdb-wire`) & Full-Stack `fdbserver` 8.0 Simulation

**Runs as a parallel track.** It depends only on the `KvStore` interface and the Milestone 4 suites, and touches only `tenax-fdb-wire` and `tenax-testkit`, so it may start after Milestone 4 and run alongside Phases 2 and 3. No Phase 3 milestone waits for it except Milestone 14.

* **Scope 2 — Pure-Blood FDB 8.0 Wire Client (`tenax-fdb-wire`):**
  * Implement the FDB 8.0.x wire protocol natively in pure safe Blood over `needs { Net, Clock, Tasks }`, taking high-level architectural inspiration from `libfdb_c` and `fdbgo` (cluster-file parsing, coordinator discovery, client-DB-info tracking, key-location cache, GRV/commit proxy routing, conflict-range serialization, versionstamp mutations, and retry loops) while deriving exact binary RPC framing from FDB 8.0.x source.
  * Keep `tenax-fdb-ffi` (`libfdb_c` 8.0.1+) permanently available via runtime configuration flag and as the differential test oracle.
* **Full-Stack `fdbserver` 8.0 C++20 Simulator Bridge:**
  * Build `tenax-fdb-sim`, a shared library that the released `fdbserver` loads through its `External` workload with the C API, so Tenax transaction, marker-recovery, sequence-epoch, and online-DDL workloads run directly inside its Buggify deterministic simulator.
  * Give each simulated SQL node its own OS thread and hand control over strictly in turn, so the engine keeps its direct style and the run stays deterministic ([ADR-0004](decisions/0004-fdbserver-simulator-bridge.md)).
  * Run every seed twice and compare both FDB's `Unseed` and a hash of all events, because invariants alone do not reveal nondeterminism. Name the fault workloads in the test file and count what reaches Tenax.
  * This tests Tenax over `libfdb_c`. `tenax-fdb-wire` cannot run there, so `SimNet` stays its test.

**Exit criteria:**
* [ ] **FDB 8.0 RPC framing PBT** (`std.Tape`) passes round-trip and malformed-packet resilience tests for every supported FDB 8.0 wire message.
* [ ] **Stateful differential conformance PBT** (`tenax-fdb-wire` ↔ `tenax-fdb-ffi`) passes across randomized `std.Tape` transaction sequences against a live FDB 8.0.1+ cluster.
* [ ] **`SimNet` TCP-level DST** passes for `tenax-fdb-wire` under packet fragmentation, proxy failover, coordinator elections, and mid-commit TCP resets.
* [ ] The full Milestone 4 real-cluster Jepsen partition suite passes with `tenax-fdb-wire` enabled as the active backend.
* [ ] Full-stack `fdbserver` 8.0 Buggify simulation runs cleanly in CI (fixed seed pack) and nightly soak runs with zero strict-serializability, marker-safety, or online-DDL consistency failures.

---

## Phase 3: v1.0 (Milestones 11–14)

Phase 3 completes Tier B logical PostgreSQL compatibility and hardens Tenax for production deployment.

### Milestone 11: Complex Data Types, GIN Inverted Indexes & ICU Collations

* Complete the PostgreSQL array types begun in Milestone 5 (table columns, multi-dimensional, slicing, array operators/aggregates), `json` and `jsonb` begun in Milestone 5 (comparison, path queries, containment `@>`, existence `?`, full `jsonb_*` OID family), and add range types, domains, enums, composite types, and `inet` and `cidr`.
* Implement **GIN inverted indexes** ([B-tree indexes first](choices.md#b-tree-indexes-first)) on FDB for `jsonb`, arrays, and `tsvector`/`tsquery` full-text search, integrated with Milestone 8 online backfill.
* Implement **ICU collations** ([ADR-0028](decisions/0028-collations.md)): `CREATE COLLATION`, per-column/per-expression `COLLATE`, and ICU sort-key encoding inside the `@budget`-gated order-preserving key codec ([ADR-0012](decisions/0012-key-encoding.md)).

**Exit criteria:**
* [ ] Tier B test groups for arrays, `json`/`jsonb`, enums, domains, ranges, full-text search, GIN indexes, and ICU collations pass in order-aware mode.
* [ ] Algebraic hash/equality PBT, wire text-vs-binary PBT, and ICU sort-order PBT pass against PostgreSQL 18 across Unicode, `jsonb`, and multi-dimensional array edge cases.
* [ ] Multi-node Blood DST passes for GIN online index backfill under concurrent `jsonb`/array updates and partitions.
* [ ] The tests of Healthchecks and Fineract give the same results as on PostgreSQL 18 ([seven more applications](choices.md#seven-more-applications)).

### Milestone 12: Procedural SQL, Triggers, Analytics & Partitioning

* Implement **`PL/pgSQL`** parser/compiler/interpreter (variables, control flow, cursors, `EXCEPTION` blocks mapped onto savepoints, `RECORD` types, `RETURN NEXT`/`RETURN QUERY`) and SQL-language functions (`CREATE FUNCTION`/`PROCEDURE`).
* Implement **triggers** (`BEFORE`/`AFTER`, `ROW`/`STATEMENT`, `INSTEAD OF`, transition tables) executing atomically inside the statement's write buffer.
* Complete the **window functions** begun with `row_number()` in Milestone 5 (`OVER`, `PARTITION BY`, `ORDER BY`, frame clauses `ROWS`/`RANGE`/`GROUPS`, `FILTER`, `WITHIN GROUP` ordered-set aggregates, `GROUPING SETS`/`CUBE`/`ROLLUP`).
* Implement **declarative table partitioning** (`RANGE`, `LIST`, `HASH` partition routing, partition pruning, `ATTACH`/`DETACH PARTITION` via [online schema changes](catalog.md#online-schema-changes)), updatable views, materialized views (`REFRESH MATERIALIZED VIEW`), generated columns (`STORED`), and `MERGE`.

**Exit criteria:**
* [ ] Tier B test groups for `plpgsql`, triggers, window functions, partitioning, views, generated columns, and `MERGE` pass in order-aware mode.
* [ ] Multi-node Blood DST passes for `PL/pgSQL` `EXCEPTION` blocks under conflicts and `commit_unknown_result`, and for concurrent `ATTACH`/`DETACH PARTITION` under partitions. A block may catch `40001`, but its transaction [never commits](decisions/0071-a-lost-snapshot-stays-lost.md).
* [ ] `std.Tape`-shrunk differential fuzzing extended to window functions, CTEs, triggers, and `JSONB`/array queries runs clean against the oracle.
* [ ] The tests of Umami and Synapse, and Temporal with its search database, give the same results as on PostgreSQL 18.

### Milestone 13: Cost-Based Planner, Statistics & Tier B Regression Climb (v1.0 Compatibility Gate)

* Implement `ANALYZE` writing PostgreSQL-compatible column statistics (null fraction, distinct count, MCVs, histograms) into FDB catalog tables (`pg_statistic`).
* Upgrade `tenax-planner` to a cost-based optimizer accounting for FDB network RTT, range-scan bandwidth, batched index lookups, hash-salt fanout, and join-order selectivity.
* Execute the parallel agent regression climb across all remaining **Tier B** test files.

**Exit criteria:**
* [ ] **100% of Tier A + Tier B** passes in order-aware mode (serially and in parallel) with frozen expected files and an empty or owner-approved ledger.
* [ ] Metamorphic planner PBT passes verifying `CostPlan(Q) ≡ SeqScan(Q)` across complex multi-join, subquery, and partitioned workloads.
* [ ] Cost-based planner demonstrably outperforms Phase 1 rule-based plans on the TPC-H derived workload, and is no slower on the TPC-C derived one.

### Milestone 14: Production Security, Operations & v1.0 Certification

* **Security:** Native TLS termination on `tenax-wire` using Blood's `pkg/tls` behind a replaceable interface ([ADR-0032](decisions/0032-blood-tls.md)), full PostgreSQL roles & privilege enforcement (`CREATE ROLE`, `GRANT`/`REVOKE`, ownership checks), and Row-Level Security (`CREATE POLICY`, `ENABLE ROW LEVEL SECURITY`).
* **Kubernetes & Operations:** Production Kubernetes manifests/Helm chart (stateless `tenax` Deployment + PDB + HPA paired with FoundationDB Kubernetes Operator), Prometheus metrics, OpenTelemetry tracing, structured audit logging, and graceful SQL-node drain.
* **Backup & Restore (FDB 8.0):** Point-in-time recovery (PITR) and cluster/database backup/restore CLI built cleanly over FDB 8.0's `fdbbackup`/`fdbrestore` (including range-targeted Bulk Dump/Load) with automated consistency checks. FoundationDB's `range_digest` needs a cluster at rest, so it compares a restored copy with a quiet source. Under load, the data checker and the history of acknowledged commits decide. One database is restored into a separate cluster and copied back ([ADR-0069](decisions/0069-one-database-can-be-restored.md)). A number per database, raised by every restore, makes all servers drop their sequence blocks and their cached catalog.
* **v1.0 Certification Soak:** Long-running multi-node certification combining Blood DST, `fdbserver` 8.0 Buggify simulation, real-cluster Jepsen partition chaos (on `tenax-fdb-wire`), TPC-C, and full Django/SQLAlchemy/application suites.
* **v1.0 benchmark report:** Repeat every benchmark in `docs/BENCHMARKS.md`, including the performance-under-faults run with phases 1–6 in one continuous run, and publish it next to the CockroachDB and YugabyteDB reference numbers.

**Exit criteria:**
* [ ] Tier B privilege and RLS test suites pass; TLS + RBAC security tests pass.
* [ ] A backup taken under active writes restores to a chosen time without losing a commit before it. `range_digest` agrees on a cluster at rest.
* [ ] One database is restored while the others stay in use.
* [ ] The performance-under-faults run passes phases 1–6, the owner's performance targets are met, and the v1.0 benchmark report is published.
* [ ] The previous release and the new one run together on one database under load and faults, through an upgrade and back again. The data checker finds nothing, and no acknowledged commit is lost. If there is no earlier release, the last milestone's build takes its place.
* [ ] v1.0 certification soak completes with zero data-integrity, serializability, or partition-recovery violations, on both Linux x86-64 and arm64, against an FDB 8.0.x release that is not marked as a pre-release.

---

## Known risks and limits of v1.0

* **PostgreSQL compatibility long tail:** `numeric` precision, date/time/timezone edge cases, implicit coercions, and `PL/pgSQL` corner cases carry deep subtleties. Mitigate aggressively with continuous `std.Tape`-shrunk differential fuzzing against the live PG 18 oracle.
* **Optimistic `40001` retries in v1.0:** Applications assuming PostgreSQL's lock-waiting `READ COMMITTED` behavior must retry `40001` errors on hot-row contention until [long transactions and lock waiting](future/long-transactions.md) are added after v1.0.
* **One view of the data for the whole transaction, also in `READ COMMITTED`:** In PostgreSQL, each statement of such a transaction sees what others have committed before it. In Tenax, all statements see the state at the first one. An application that waits inside a transaction for a change made by another session never sees it.
* **`FOR UPDATE` does not protect work outside the database:** Two sessions can both read a row with `FOR UPDATE`, and both can send an e-mail, before one of them fails at `COMMIT`. In PostgreSQL the second one would have waited.
* **`SKIP LOCKED` does not skip:** It is an error unless `tenax.skip_locked` is set. With the setting, workers that ask for the next job at the same time get the same one, and all but one fail at `COMMIT`. More workers do not make such a queue faster, and work outside the database may be done twice.
* **A plain `SELECT` can make a writing transaction fail:** In PostgreSQL's usual levels only written and locked rows matter. In Tenax everything that a writing transaction has read counts, also a report over a whole table.
* **`40001` instead of `23505`:** Two sessions that insert the same key at the same time get "please try again" for the second one, and not "duplicate key". The second try then gets `23505`.
* **`08007` must not be repeated blindly:** It means that nobody knows whether the commit happened. The .NET driver Npgsql treats it as a harmless temporary error.
* **Locks that only the application knows:** Advisory locks will really lock ([ADR-0074](decisions/0074-advisory-locks-lock.md)). How, and what `LOCK TABLE` and `lock_timeout` do, is decided before Milestone 3.
* **10 MB per transaction, and long transactions only on quiet data:** A transaction may last longer than 5 seconds while nobody changes what it has read, otherwise it fails with `40001`. Larger atomic migrations fail cleanly until [long transactions](future/long-transactions.md) are implemented; bulk loads and DDL are solved in Phase 1–2 via opt-in chunked `COPY`, batched maintenance DML, and F1 online DDL. Milestone 7 measures how much this hurts real applications. Keycloak's normal first start is one known case: its tables are installed from its SQL export until a test shows that the normal way works.
* **Blood is pre-alpha:** Weekly releases may break code, the ownership checker accepts some unsafe programs, and compiler bugs can look like engine bugs. Mitigated by an exact pin, weekly upgrades behind every gate, and Milestone P.
* **FDB 8.0 is marked pre-release:** Mitigated by taking patch releases promptly and the v1.0 certification requirement in [ADR-0009](decisions/0009-foundationdb-8.md).
* **Interpreted DST is slow and small:** Milestone P measured about 1,000 minimal transactions per second per process and about 2,400 per seed ([ADR-0003](decisions/0003-simulation-speed.md)). If Milestone 2's own measurement leaves too little to find real bugs, escalate to the owner.
* **One OS thread per waiting task:** Blood stops at 256 to 512 threads per process, so a careless wait can stop a whole SQL node. Mitigated by the rule in [ADR-0001](decisions/0001-fdb-callbacks.md) and the idle-connection gate in Milestone 1. Check on every Blood upgrade whether the limit is gone.
* **FDB 8.0 wire protocol maintenance (`tenax-fdb-wire`):** FoundationDB's internal RPC wire protocol changes with every minor version, and only patch releases fit together. With this client, an upgrade of FoundationDB has to wait for a release of Tenax. Mitigated by pinning FDB 8.0.x, retaining `tenax-fdb-ffi` (`libfdb_c`) as a permanent fallback and differential oracle, and running continuous stateful conformance PBT between both clients.
* **Analytical full-table scans:** Because FDB has no storage-side filter pushdown, wide analytical scans move every examined row over the network. Tenax v1.0 targets OLTP and indexed operational queries.
* **Monotonic key hotspots:** Mitigated in Phase 1 for keyless tables via random 128-bit IDs and in Phase 2 for sequential primary keys/timestamps via hash-salted indexes ([ADR-0011](decisions/0011-hash-buckets.md)).

# Architecture

What the system is made of, how a statement passes through it, and which package does what.

Related: [foundationdb.md](foundationdb.md) for the limits underneath, [PLAN.md](PLAN.md) for what is built when.

## System model

* **Strictly CP:** FoundationDB guarantees **strict serializability** (linearizability + serializability) and never allows split-brain. Under a network partition, the side holding coordinator/TLog quorum continues serving transactions; the minority side blocks or fails closed.
* **Stateless, masterless SQL tier:** Every `tenax` SQL node is identical and holds zero durable state. Clients connect to any SQL node behind any L4/TCP load balancer; losing a SQL node drops only its active client sockets.
* **Operationally masterless storage tier:** FDB has no static primary node. It dynamically elects internal stateless/stateful roles (Cluster Controller, Sequencer, Proxies, Resolvers, TLogs) and fails them over automatically in seconds.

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

## Life of a statement

1. `tenax-wire` decodes the PostgreSQL v3 message and dispatches SQL to the session state machine.
2. `tenax-parser` invokes `tenax-parser-ffi` (`libpg_query`) and converts the result into pure Blood AST structs.
3. `tenax-txn` ensures an active `linear` transaction handle, snapshot-reads `\xff/metadataVersion`, and refreshes the node's catalog cache if stale.
4. `tenax-binder` resolves identifiers, types, overloads, and implicit casts against the catalog merged with any uncommitted transaction-local DDL overlay, and adds a read-conflict range on the schema key of every object and name it used (D8).
5. `tenax-planner` generates a physical plan (closed tagged enum tree pushing point lookups, index range scans, covering scans, and batched lookups where possible).
6. `tenax-executor` executes the plan inside a query-scoped `std.mem.Arena`: reads merge FDB snapshots with the transaction's local write buffer; writes land only in the local write buffer tagged with the current statement ID.
7. On `COMMIT`, `tenax-txn` consumes the `linear` transaction handle, writes the shard-prefixed transaction marker key, flushes buffered mutations to FDB, commits atomically, and forces compile-time consumption of any `linear` `CommitUnknownToken` if the commit outcome is ambiguous.
8. `tenax-wire` encodes rows (text or binary) or PostgreSQL-exact errors back to the client.

## Packages

**FFI isolation.** Only `tenax-parser-ffi`, `tenax-fdb-ffi` and, from Milestone 10, `tenax-fdb-sim` may declare `ffi: Ffi { .. }` in their `package.blood`. (`allow_ffi: true` is what a *dependent* sets on its `Dep` or `Grant` for one of these packages, which every package needs whose `main` or tests provide the C service; it appears nowhere else.) No program or other package may depend on `tenax-fdb-sim`. All other packages—including the Phase 2 pure-Blood FDB wire client (`tenax-fdb-wire`)—must be pure safe Blood with explicit `needs` capability sets so any module can be dropped into a DST or PBT harness without modifying production code.

| Package | FFI? | Responsibility |
|---|---|---|
| `tenax-parser-ffi` | Declares `ffi` | Minimal C FFI wrapper around `libpg_query` (PostgreSQL 18). |
| `tenax-fdb-ffi` | Declares `ffi` | Scope 1: Thin (~1k–2k LOC) C FFI wrapper around `libfdb_c` (FDB 8.0.1+, API version 800), bridging FDB future callbacks into Blood's structured task runtime. Kept permanently as a config fallback and differential oracle. |
| `tenax-fdb-sim` | Declares `ffi` | Phase 2 (Milestone 10): C shim and `KvStore`, clock and random layers that run Tenax inside FDB's own simulator. Built only as a shared library that `fdbserver` loads; nothing depends on it. |
| `tenax-fdb-wire` | Pure Blood | Scope 2 (Phase 2): Pure-Blood FDB 8.0.x wire protocol client (~8k–15k LOC) over `needs { Net, Clock, Tasks }`, architecturally inspired by `libfdb_c` and `fdbgo` with binary RPC framing derived from FDB 8.0.x. |
| `tenax-wire` | Pure Blood | Native PostgreSQL v3 wire protocol, SCRAM-SHA-256 & TLS auth, session state machine, portals, prepared statements. |
| `tenax-parser` | Pure Blood | Pure Blood AST definitions and conversion from `tenax-parser-ffi`. |
| `tenax-types` | Pure Blood | Datum representation, text/binary I/O, casts, comparisons, hashing, `numeric`, date/time, a small part of arrays, and in Phase 3 all of arrays, `jsonb` and ICU collations. |
| `tenax-builtins` | Pure Blood | Built-in functions, operators, aggregates, and window functions keyed by PostgreSQL OID. |
| `tenax-catalog` | Pure Blood | Catalog model, build-time `*.dat` bootstrap, `pg_catalog`/`information_schema` tables, `metadataVersion` cache, transaction-local DDL overlay, Phase 2 F1 schema state machine. |
| `tenax-binder` | Pure Blood | Name resolution, overload resolution, implicit coercion, view expansion, Phase 3 `PL/pgSQL` & trigger binding. |
| `tenax-planner` | Pure Blood | Logical rewrites, physical planning, Phase 2 salt-bucket merge planning, Phase 3 statistics & cost model. |
| `tenax-executor` | Pure Blood | Closed-enum pull-based Volcano operators over query-scoped `std.mem.Arena` batches, concurrent `scope`-fanned index lookups, Phase 3 `PL/pgSQL` VM & window/partition operators. |
| `tenax-storage` | Pure Blood | Swappable `KvStore` capability, `@budget`-gated order-preserving key codec, versioned row codec + chunking, write buffer, deterministic fault-injecting `SimKvStore`. |
| `tenax-txn` | Pure Blood | `linear` transaction handles, savepoints, `linear` `commit_unknown_result` marker + GC watermark resolution, automatic retry policy, FDB error mapping, epoch-fenced sequences. |
| `tenax-server` | Pure Blood | Server binary, root supervisor `scope`, CLI, config, metrics, locality/hot-range reporter, Phase 2 backfill worker & marker GC sweeper, Phase 3 backup/restore CLI. |
| `tenax-testkit` | Pure Blood | Regression runner, oracle differ, scoreboard, `std.Tape`-shrunk differential query fuzzer, Blood multi-node DST harness, `pkg/verify` specs, Jepsen-style real-cluster chaos harness, Phase 2 workloads for the `fdbserver` 8.0 simulator. |

## D17. Security, multi-database tenancy, licensing & deployment

* **Multi-database tenancy:** One FDB cluster hosts multiple logical SQL databases separated by database OID prefix (`CREATE DATABASE` / `DROP DATABASE` via range clear).
* **Security:** Phase 1 ships SCRAM-SHA-256 and trust auth without TLS; Phase 3 adds TLS, roles/privileges (`GRANT`/`REVOKE`), and row-level security (RLS).
* **TLS and cryptography:** Use Blood's own `pkg/tls` (server side, TLS 1.3 only) and `std.crypto`, behind a service interface so an audited library can replace them. Both are unaudited; say so in the README, the documentation, and a startup log line when TLS is on.
* **FDB is not a security boundary:** anyone who can reach the FDB cluster can read and write every database. Deployment guides must keep it on a private network.
* **Platforms:** Linux x86-64 and arm64. macOS may work for development but is not supported.
* **Deployment:** Phase 1 targets Docker Compose; Phase 3 adds Kubernetes deployment manifests/operator integration and FDB 8.0 backup/restore tooling.
* **License:** `Apache-2.0` with top-level `NOTICE` for any PostgreSQL-derived code/data.
* **Zero AGPL code.** Do not copy code from AGPL projects (such as `pgfdb` or `pgrust`); reading them for design reference only is permitted. Porting from PostgreSQL's own source is allowed under the PostgreSQL License; retain the PostgreSQL copyright header in every ported file and in a top-level `NOTICE`. The same rule covers GPL and source-available extensions ([future/extensions.md](future/extensions.md)): implement their documented behaviour, never copy their code.

## Sources

* Anomaly `blood` Language & Verification Toolchain: https://github.com/anomalyco/blood
* `pgfdb` (AGPL — conceptual reference only, do not copy): https://github.com/fabianlindfors/pgfdb

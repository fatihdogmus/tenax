# Architecture

What the system is made of, how a statement passes through it, and which package does what.

* [The system in one page](#the-system-in-one-page)
* [Life of a statement](#life-of-a-statement)
* [The ideas that shape everything](#the-ideas-that-shape-everything)
* [Packages](#packages)
* [Databases, security and deployment](#databases-security-and-deployment)

This describes the design, also the parts that do not exist yet. The [plan](plan/README.md) says what is built when. Why it was designed this way is in the [decision records](decisions/README.md).

## The system in one page

Records: [ADR-0006](decisions/0006-all-data-in-foundationdb.md), [ADR-0005](decisions/0005-written-in-blood.md)

Tenax is a SQL database made of two layers:

* **SQL nodes** (`tenax`) speak PostgreSQL's protocol, understand SQL, plan and run queries. All of them are the same, and none of them stores anything. They are written in Blood.
* **FoundationDB** stores everything: rows, indexes, the catalog, sequences and Tenax's own bookkeeping. It is a distributed key-value store: sorted keys, each with a value, and transactions over any of them. It copies the data to several machines, spreads it, and replaces failed machines by itself.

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

The line above FoundationDB names three ways to reach a store. A SQL node uses one of them and cannot tell the difference: FoundationDB's C client, from Phase 2 a client written in Blood, and in tests a simulated store that can fail on purpose.

What follows from this split:

* **Losing a SQL node loses no data.** Only its open connections break. Clients connect to any other node, behind any L4/TCP load balancer.
* **There is no main server on either layer.** FoundationDB has no static primary node. It elects its internal roles (Cluster Controller, Sequencer, Proxies, Resolvers, TLogs) and fails them over automatically in seconds.
* **Consistency comes before availability** (strictly CP). FoundationDB guarantees **strict serializability** (linearizability + serializability) and never allows split-brain. Under a network partition, the side holding coordinator/TLog quorum continues serving transactions; the minority side blocks or fails closed.
* **FoundationDB's limits are Tenax's limits.** A transaction writes at most 10 MB, and lasts longer than about 5 seconds only while nobody changes what it has read. The store cannot filter or compute. [foundationdb.md](foundationdb.md#limits) lists them all.

## Life of a statement

Take `UPDATE accounts SET balance = balance - 100 WHERE id = 1`:

1. **Receive.** `tenax-wire` decodes the PostgreSQL v3 message and dispatches the SQL to the session state machine.
2. **Parse.** `tenax-parser` invokes `tenax-parser-ffi` (`libpg_query`, PostgreSQL's own parser) and converts the result into pure Blood AST structs.
3. **Take a view of the data.** `tenax-txn` ensures an active `linear` transaction handle, snapshot-reads `\xff/metadataVersion`, and refreshes the node's catalog cache if stale. From here on the transaction sees the database as it was at this moment.
4. **Understand the names.** `tenax-binder` resolves identifiers, types, overloads, and implicit casts against the catalog merged with any uncommitted transaction-local DDL overlay, and adds a read-conflict range on the schema key of every object and name it used. If someone changes the table meanwhile, this transaction [cannot commit](catalog.md#which-transactions-a-schema-change-aborts).
5. **Plan.** `tenax-planner` generates a physical plan (closed tagged enum tree pushing point lookups, index range scans, covering scans, and batched lookups where possible). Here it reads one row by its key.
6. **Run.** `tenax-executor` executes the plan in batches of rows. Each batch owns its memory and is moved from operator to operator. Reads merge FDB snapshots with the transaction's local write buffer; writes land only in the local write buffer tagged with the number of the command.
7. **Commit.** On `COMMIT`, `tenax-txn` consumes the `linear` transaction handle, writes the shard-prefixed transaction marker key, flushes buffered mutations to FDB, commits atomically, and forces compile-time consumption of any `linear` `CommitUnknownToken` if the commit outcome is ambiguous. If another transaction changed the row first, the client gets error `40001`. A statement on its own, outside `BEGIN`, commits at once and is [repeated automatically](transactions.md#automatic-retry) if that is safe.
8. **Answer.** `tenax-wire` encodes rows (text or binary) or PostgreSQL-exact errors back to the client.

## The ideas that shape everything

| Idea | In short | Read more |
|---|---|---|
| **PostgreSQL's own parts are used where possible** | Its parser, its catalog files and its error texts. A real PostgreSQL server settles what is unclear | [postgres-compatibility.md](postgres-compatibility.md) |
| **Rows are sorted keys** | A row is stored under its primary key, an index entry under the indexed values. Keys are encoded so that their bytes sort like the SQL values | [storage.md](storage.md) |
| **One SQL transaction is one FoundationDB transaction** | Always the strictest isolation. Nobody waits for locks: on a conflict, one side fails with `40001` | [transactions.md](transactions.md) |
| **An unknown commit is settled, never guessed** | Every writing transaction leaves a marker, by which a node finds out what became of its commit | [transactions.md](transactions.md#unknown-commits) |
| **Schema changes are transactions too** | They abort only the transactions that used the changed object | [catalog.md](catalog.md) |
| **Everything outside comes in through capabilities** | Clock, network, storage, tasks and random numbers can each be replaced. So a test can run several nodes on a simulated cluster, and repeat any failure exactly | [testing.md](testing.md) |
| **Waiting is expensive** | Each waiting task holds a system thread, so a server never keeps one waiting task per client, read or lock | [foundationdb.md](foundationdb.md#the-client) |

## Packages

Record: [ADR-0042](decisions/0042-three-ffi-packages.md)

A statement passes through the packages roughly in this order: `tenax-wire`, `tenax-parser`, `tenax-binder`, `tenax-planner`, `tenax-executor`, `tenax-txn`, `tenax-storage`, and then one of the FoundationDB clients. `tenax-server` holds them together: its `Connection` takes the bytes of one client and says what to do next, and the server around it ([server.md](server.md)) owns the sockets, the tasks and the queue.

**The packages of a query.** `tenax-plan` holds the data, and `tenax-binder`, `tenax-planner` and `tenax-executor` use it but never each other. The order is `tenax-types`, `tenax-storage` and `tenax-wire`, then `tenax-plan`, then `tenax-builtins`, then the other three. `tenax-plan` takes only data types from the packages below it. Only `tenax-server` knows them all.

**Folders.** The packages of the database are in `pkg/`, each in a folder named like the package without `tenax-`. `testkit/`, `history/` and `bloodarch/`, which are not part of the database, are beside it. A package with more than about 15 files sorts them into subfolders by topic. These stay in the namespace of the package, and tests stay beside the code they test.

**FFI isolation.** Only `tenax-parser-ffi`, `tenax-fdb-ffi` and, from Milestone 10, `tenax-fdb-sim` may declare `ffi: Ffi { .. }` in their `package.blood`. (`allow_ffi: true` is what a *dependent* sets on its `Dep` or `Grant` for one of these packages, or for a package that depends on one. It appears nowhere else.) No program or other package may depend on `tenax-fdb-sim`. All other packages, including the Phase 2 pure-Blood FDB wire client (`tenax-fdb-wire`), must be pure safe Blood with explicit `needs` capability sets so any module can be dropped into a DST or PBT harness without modifying production code.

**Checked on every push.** `testkit/architecture_tests.blood` lists which packages each package may use, and which packages may use a limited name such as a socket, a clock or the simulated store. [BloodArch](../bloodarch/README.md), a package of its own that uses nothing of Tenax and can move into its own repository later, compares these lists and every `package.blood` with what the code really uses, and refuses circles. Whoever adds a package or a use adds it to the list and to the `package.blood`.

**Access to the computer.** Every `package.blood` states with `caps` what the package may provide and what its programs may need, and with `test_caps` what tests may in addition; Blood refuses the rest. `caps` does not limit what a function that only says `needs { ... }` may receive from its caller; `std.perf` and `dbg` need no capability, and `testkit/architecture_tests.blood` limits those and the network and host services instead. The libraries have no access in `caps`, except for a clock that [only tests need](blood-problems.md#reported). When Blood refuses a capability, add it only if the package's job needs it.

| Package | FFI? | Responsibility |
|---|---|---|
| `tenax-parser-ffi` | Declares `ffi` | Minimal C FFI wrapper around `libpg_query` (PostgreSQL 18). Also the few operating system calls that Blood's library lacks. |
| `tenax-fdb-ffi` | Declares `ffi` | Scope 1: Thin (~1k–2k LOC) C FFI wrapper around `libfdb_c` (FDB 8.0.1+, API version 800), bridging FDB future callbacks into Blood's structured task runtime. Kept permanently as a config fallback and differential oracle. |
| `tenax-fdb-sim` | Declares `ffi` | Phase 2 (Milestone 10): C shim and `KvStore`, clock and random layers that run Tenax inside FDB's own simulator. Built only as a shared library that `fdbserver` loads; nothing depends on it. |
| `tenax-fdb-wire` | Pure Blood | Scope 2 (Phase 2): Pure-Blood FDB 8.0.x wire protocol client (~8k–15k LOC) over `needs { Net, Clock, Tasks }`, architecturally inspired by `libfdb_c` and `fdbgo` with binary RPC framing derived from FDB 8.0.x. |
| `tenax-wire` | Pure Blood | Native PostgreSQL v3 wire protocol, SCRAM-SHA-256 & TLS auth, SASLprep for passwords, session state machine, portals, prepared statements. |
| `tenax-parser` | Pure Blood | Pure Blood AST definitions and conversion from `tenax-parser-ffi`. |
| `tenax-settings` | Pure Blood | PostgreSQL's settings (`SET`, `SHOW`, `RESET`): their table, the check of each value, and what a transaction does to them. |
| `tenax-types` | Pure Blood | Datum representation, text/binary I/O, casts, comparisons, hashing, `numeric`, date/time, time zones (it reads their files from bytes that a caller gives it), Unicode normalization (NFKC), a small part of arrays, `json` and `jsonb` as stored values, and in Phase 3 all of arrays and JSON, and ICU collations. |
| `tenax-copy` | Pure Blood | The formats of `COPY`: its options, and text, CSV and binary data read into rows of fields and written from them, with PostgreSQL's errors. It knows neither tables nor sockets. |
| `tenax-plan` | Pure Blood | The data that passes between binder, planner and executor, and plain functions on it: expressions, [bound statements, plans](execution.md#from-the-statement-to-its-rows) and batches of rows. |
| `tenax-builtins` | Pure Blood | Built-in functions, operators, aggregates, and window functions keyed by PostgreSQL OID, and the evaluation of expressions. |
| `tenax-catalog` | Pure Blood | Catalog model, build-time `*.dat` bootstrap, PostgreSQL's own types, functions, operators and casts in memory, `pg_catalog`/`information_schema` tables, `metadataVersion` cache, transaction-local DDL overlay, Phase 2 F1 schema state machine. |
| `tenax-binder` | Pure Blood | Name resolution, overload resolution, implicit coercion, view expansion, Phase 3 `PL/pgSQL` & trigger binding. |
| `tenax-planner` | Pure Blood | Logical rewrites, physical planning, Phase 2 salt-bucket merge planning, Phase 3 statistics & cost model. |
| `tenax-executor` | Pure Blood | Closed-enum pull-based Volcano operators over batches of rows, many index lookups at once through the [read queue](execution.md#the-read-queue), Phase 3 `PL/pgSQL` VM & window/partition operators. |
| `tenax-storage` | Pure Blood | Swappable [`KvStore` capability](foundationdb.md#the-capability-kvstore), what each FoundationDB error means, `@budget`-gated order-preserving key codec, versioned row codec + chunking, [layouts](storage.md#key-layout) from which all keys and ranges are built, deterministic fault-injecting `SimKvStore`. |
| `tenax-txn` | Pure Blood | [One SQL transaction](transactions.md#using-tenax-txn) as a `linear` handle: write buffer, savepoints, everything it has read, its size limit, renewed snapshots, the marker and what became of an unknown commit, the sweep of old markers, conflict ranges of foreign keys, FDB error mapping. Later the automatic retry policy and epoch-fenced sequences. |
| `tenax` | Pure Blood | Only the `main` of the program `tenax`, which chooses the real FoundationDB client, parser and time zones. Blood lets the `main` of a package provide C code only if no other package depends on it, and `tenax-testkit` depends on `tenax-server`. |
| `tenax-server` | Pure Blood | What the program `tenax` does: options, users, client connections, the statement queue, the log, metrics, locality/hot-range reporter, Phase 2 backfill worker & marker GC sweeper, Phase 3 backup/restore CLI. |
| `tenax-history` | Pure Blood | The [history checker](testing.md#the-history-checker): judges the record of a simulated run by replaying its commits on a simple reference database. Only tests use it, and it knows nothing of the other packages. |
| `tenax-testkit` | Pure Blood | Regression runner, wire script runner, load test, oracle differ, scoreboard, `std.Tape`-shrunk differential query fuzzer, Blood multi-node DST harness, `pkg/verify` specs, Jepsen-style real-cluster chaos harness, Phase 2 workloads for the `fdbserver` 8.0 simulator. |

## Databases, security and deployment

Records: [ADR-0031](decisions/0031-databases-by-key-prefix.md), [ADR-0032](decisions/0032-blood-tls.md), [Linux only](choices.md#linux-only), [correct first, fast later](choices.md#correct-first-fast-later)

* **Multi-database tenancy:** One FDB cluster hosts multiple logical SQL databases separated by database OID prefix (`CREATE DATABASE` / `DROP DATABASE` via range clear).
* **FDB is not a security boundary:** anyone who can reach the FDB cluster can read and write every database. Deployment guides must keep it on a private network.
* **Security:** Phase 1 ships SCRAM-SHA-256 and trust auth without TLS; Phase 3 adds TLS, roles/privileges (`GRANT`/`REVOKE`), and row-level security (RLS).
* **TLS and cryptography:** Use Blood's own `pkg/tls` (server side, TLS 1.3 only) and `std.crypto`, behind a service interface so an audited library can replace them. Both are unaudited; say so in the README, the documentation, and a startup log line when TLS is on.
* **Platforms:** Linux x86-64 and arm64. macOS may work for development but is not supported.
* **Deployment:** Phase 1 targets Docker Compose and brings a first [Helm chart](plan/milestone-7.4.md) for Kubernetes; Phase 3 makes it ready for production and adds FDB 8.0 backup/restore tooling. Tenax and FoundationDB are deployed, scaled and upgraded separately ([ADR-0078](decisions/0078-deployed-and-scaled-separately.md)). The image of Tenax holds FoundationDB's client library, never its server.

### How clients reach a server

Record: [ADR-0077](decisions/0077-one-address-through-haproxy.md)

An application, or its connection pool, knows one address: that of HAProxy, which we ship with [a configuration of its own](../deploy/haproxy.cfg). `compose.servers.yaml` starts it with three servers. Order from the client's side: application, its pool or PgBouncer if there is one, HAProxy, Tenax, FoundationDB.

* **HAProxy sends a new connection to the server with the fewest open ones.** The session stays there until it ends. If a server refuses the connection or does not answer, HAProxy tries another one before the client notices. One case is left: a client that is waiting for a server in the moment when HAProxy gives this server up is cut together with its sessions, and has to connect again.
* **The health check says what a server is doing.** 200: ready. 404: leaving, so it keeps its sessions and gets no new ones. No answer: gone, so its sessions are cut and clients can connect again at once. A server that is still starting is not ready.
* **A server leaves in this order:** it says 404 and goes on accepting clients until HAProxy has noticed, and only then begins its [shutdown](server.md#shutdown).
* **A new server** is found by its name in DNS, without a change of the configuration, and gets its share of new connections slowly at first, but none before it is ready.
* **DNS only adds servers.** Many systems take a server out of DNS as soon as it is told to stop. So HAProxy keeps an address for some minutes after DNS has dropped it, and only the health check decides that a server is gone.
* **Idle sessions are not cut.** The load balancer's own time limits are longer than Tenax's, and keepalive packets show when a client is gone.
* **HAProxy has no limit of connections per server.** Tenax refuses with PostgreSQL's error, and a cancel request must get through when a server is full.
* **HAProxy must not be a single point of failure.** In Kubernetes several run behind one address. On own machines one runs beside each application, which then connects to its own machine.
* **PgBouncer is optional,** because an idle session costs a Tenax server only memory. It helps clients that connect very often. It belongs beside the application, in front of HAProxy.
* **No load balancer between Tenax and FoundationDB.** Every Tenax server must reach every FoundationDB process directly. The client library learns from the coordinators where the data is, picks a copy, and follows when machines change.

### Licence and code from others

Records: [Apache License 2.0](choices.md#apache-license-20), [no AGPL or GPL code](choices.md#no-agpl-gpl-or-source-available-code), [recordings count as code](choices.md#recordings-count-as-code), [CockroachDB's code](choices.md#code-from-cockroachdb)

* **License:** `Apache-2.0` with top-level `NOTICE` for any PostgreSQL-derived code/data.
* **Zero AGPL code.** Do not copy code from AGPL projects (such as `pgfdb` or `pgrust`); reading them for design reference only is permitted. The same rule covers GPL and source-available extensions ([future/extensions.md](future/extensions.md)): implement their documented behaviour, never copy their code.
* Porting from PostgreSQL's own source is allowed under the PostgreSQL License; retain the PostgreSQL copyright header in every ported file and in a top-level `NOTICE`.

## Sources

* Anomaly `blood` Language & Verification Toolchain: https://github.com/anomalyco/blood
* `pgfdb` (AGPL — conceptual reference only, do not copy): https://github.com/fabianlindfors/pgfdb

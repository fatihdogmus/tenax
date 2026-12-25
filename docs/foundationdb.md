# FoundationDB

What FoundationDB 8.0 gives us, what it does not allow, and how Tenax talks to it.

Related: [transactions.md](transactions.md#unknown-commits) for what we do with unknown commit results, [ADR-0006](decisions/0006-all-data-in-foundationdb.md) for why Tenax builds on it.

## Limits

These hold for FDB 8.0.1+ and API version 800. Verify exact numeric limits against the FoundationDB 8.0 "Known Limitations" documentation.

| Property / Limit | Value | Architectural Consequence for Tenax |
|---|---|---|
| Transaction duration | ~5 seconds | FDB retains ~5s of MVCC version history. A snapshot older than that fails with `transaction_too_old`, so longer SQL transactions [renew theirs](transactions.md#renewing-the-snapshot). Long bulk loads and index builds cannot run inside a single FDB transaction. |
| Transaction write size | 10 MB | One atomic transaction cannot exceed 10 MB of mutations. The limit is 10,000,000 bytes and also counts conflict-range keys. FDB recommends staying under 1 MB, so batch jobs target about 1 MB per transaction. Transactions reject >10 MB; only [opted-in `COPY`](transactions.md#limits-and-copy) and Phase 2 online DDL chunk across transactions. |
| Key size | 10 kB | Indexed key values have an enforced size ceiling. |
| Value size | 100 kB | Large rows are transparently chunked across adjacent KV entries. |
| Optimistic concurrency | Conflict detection at commit | FDB does not block on row locks; conflicting transactions abort at commit with `not_committed` → SQLSTATE `40001`. |
| No storage-layer compute | KV reads only | All filtering, projection, and aggregation happen in SQL nodes; pipelined concurrent batch reads are critical. |
| Unknown commit outcome | `commit_unknown_result`, `transaction_timed_out`, `cluster_version_changed` | Commit status is ambiguous after any of these. `libfdb_c` makes sure the original commit is no longer in flight only before returning `commit_unknown_result`; after the other two it **may still commit later**. Requires idempotency markers, an abort fence, and fail-closed GC ([unknown commits](transactions.md#unknown-commits)). |
| Automatic idempotency | "In development and not ready for general use" in 8.0.1 | Not used. Tenax keeps its own [markers](transactions.md#unknown-commits). |
| FDB 8.0 upgrades leveraged | API 800, C++20 `fdbserver`, `range_digest`, Bulk Dump/Load, gRPC `ControlService` | Leaner `fdb_c.h` surface (deprecated multitenancy/metaclusters/blob granules removed), cleaner simulator builds without the legacy Flow transpiler, and partition-independent storage fingerprinting for Phase 3 backup verification. |

**Storage engine.** Fault tests and benchmarks run on FoundationDB's RocksDB engine (`ssd-rocksdb-v1`) from Milestone 4 on ([RocksDB](choices.md#rocksdb-for-fault-tests-and-benchmarks)). Tenax itself never depends on the engine.

## The client

Records: [ADR-0030](decisions/0030-two-foundationdb-clients.md), [ADR-0001](decisions/0001-fdb-callbacks.md)

Tenax first uses FoundationDB's C client, and later one written in Blood.

* **Phase 1, `tenax-fdb-ffi`:** Thin (~1k–2k LOC) FFI wrapper around `libfdb_c` (FDB 8.0.1+, API version 800) so Phase 1 ships rapidly on Apple's battle-tested client. A small C callback writes an `eventfd` per open transaction, and the task waits on it through `std.sys.Poll`.
* **Never one waiting task per client, read or lock.** In Blood 0.0.22 every waiting task holds an operating system thread, and a process stops at 512 of them on 32 CPUs (256 on small machines); past that, all other tasks stop too. So one task starts many reads and then waits for them, a few tasks watch all idle client connections, and the number of open transactions has a hard limit. This is the *thread rule*.
* **Read versions are never kept or shared by Tenax.** `libfdb_c` already fetches one read version for all transactions that ask at the same time, as long as the process uses one database object. FDB's read version cache (`use_grv_cache`) stays off: it can miss what another server committed in the last 100 ms, which breaks [strict serializability](decisions/0015-always-strictly-serializable.md). `tenax-fdb-wire` must follow the same rule: a fetched version may only be given to transactions that were already waiting when the fetch began.
* **Phase 2, `tenax-fdb-wire`:** Pure-Blood FDB 8.0.x wire protocol client (~8k–15k LOC) built over `needs { Net, Clock, Tasks }`, eliminating `libfdb_c` C++ callback threads and unlocking TCP-level `SimNet` DST. Because `fdbgo` targets the older FDB 7.3 protocol, use `fdbgo` and `libfdb_c` for high-level client architecture (coordinator discovery, cluster-file parsing, location caching, GRV/commit proxy routing, retry loops), while deriving exact binary RPC framing from FDB 8.0.x source and verifying it continuously via differential PBT against `tenax-fdb-ffi`.
* **Permanent oracle & fallback:** Retain `tenax-fdb-ffi` permanently behind a runtime configuration flag and as the differential test oracle for `tenax-fdb-wire`. `tenax-fdb-ffi` stays the default until every Milestone 10 gate passes; switching the default is an owner decision.
* **Explicitly excluded:** Rewriting `fdbserver` itself in Blood is out of scope. The plan calls the C client Scope 1, the Blood client Scope 2 and this Scope 3.

## Overload

Record: [ADR-0053](decisions/0053-bounded-statement-queue.md)

An overloaded server refuses work early instead of doing all of it slowly. This section holds the rules. [server.md](server.md) says how the program follows them, with every setting and its default.

* **One queue.** At most `tenax.max_running_statements` run at a time, clearly fewer than the limit of the [thread rule](#the-client). Others wait in a queue that is limited in length and in time. They wait **before** the read version is fetched, as data and not as waiting threads.
* **Order.** Statements of open transactions come before new transactions. `COMMIT`, `ROLLBACK` and the resolver of [unknown commits](transactions.md#unknown-commits) do not wait in the queue.
* **Every wait has an end** and can be cancelled: the queue, the read version, reads, the client's socket. A commit that was sent is the exception. It is never reported as cancelled (`57014`), because it may still succeed. It is resolved as an [unknown commit](transactions.md#unknown-commits).
* **Memory** is reserved from a server-wide budget before it is used. If there is not enough, the statement that asks fails, not the server.
* **Retries** happen in one place, with a limit, random pauses and a budget per server. When the budget is used up, the client gets the error.
* **Background work** (backfill, marker sweeper) runs with FDB's batch priority. The resolver of unknown commits does not, because FDB may stop batch work completely.
* **One at a time per server:** catalog reload, resolving unknown commits, and reserving a block of each sequence. Others wait for the result.
* **Refusing is cheap.** Refusals are counted, and only some of them are logged.
* **The log holds no SQL.** Each statement writes at most one line when it ends, also when it fails: numbers, times, the SQLSTATE, a fingerprint of the statement and the counts of FoundationDB trips. Never the text, a parameter, an error's `DETAIL` or its filled-in message, because these can contain passwords and data.

| Situation | SQLSTATE |
|---|---|
| Too many connections | `53300` |
| Queue full, or waited too long | `53000` |
| Memory budget used up | `53200` |
| Transaction larger than Tenax's limit | `54000` |
| `statement_timeout`, or cancelled by the client | `57014` |
| `idle_in_transaction_session_timeout`, `transaction_timeout` | `25P03`, `25P04` |
| Starting: catalog not loaded or format version not checked | `57P03` |
| Shutting down | `57P01` |

**Health checks.** A load balancer asks only about the server itself: started, catalog loaded, not shutting down. Trouble with FoundationDB is reported to monitoring and never removes or restarts a server, because it hits all servers at once.

### Slow clients

Record: [ADR-0066](decisions/0066-slow-clients-hold-memory-not-threads.md)

* **A slow client never holds a thread.** Writing to a client's socket does not block. What does not fit is kept as data, and the tasks that watch idle connections send it later. A message that was begun is always finished, or the connection is closed.
* **Results run ahead of the client,** up to `tenax.result_buffer` bytes per session, taken from the memory budget. A reading statement outside `BEGIN` whose result fits ends its FoundationDB transaction before the client has read it.
* **At the limit the statement pauses,** gives its place back, and keeps no thread. Its [snapshot is renewed](transactions.md#renewing-the-snapshot) like that of any open transaction. It goes on ahead of new statements. If its data has changed meanwhile, it fails with `40001`, and the `HINT` says that the client read too slowly for a result of this size.
* **Portals** (results fetched in portions) follow the same rule.
* A connection that accepts no byte for `tenax.client_write_timeout` is closed, and its transaction is rolled back. `tcp_keepalives_*` and `tcp_user_timeout` work as in PostgreSQL.

### Before login

A client that has not proved who it is gets little:

* `authentication_timeout` (one minute, as in PostgreSQL) for everything until the login is complete.
* At most 10,000 bytes for the first message, 1,024 for a SCRAM message and 65,535 for a password. A length is checked before memory is reserved for it. After login, a message that does not fit into the budget is read and thrown away, and the statement gets `53200`.
* Its own limit for the number of unfinished logins, so that they cannot use up `max_connections`. Too many get `53300`.
* No message is acted on out of turn: nothing but login messages before the login is complete, and nothing that arrived in the same packet as a request for encryption.

### Cancel requests

Record: [ADR-0064](decisions/0064-a-cancel-finds-its-server.md)

A cancel request arrives on a new connection, and so perhaps at another server.

* The process number is a positive `int4`: 11 bits for the server, 20 bits for the session. It is what `pg_backend_pid()` returns. The secret is random, 4 bytes long, or 32 if the client asked for protocol 3.2.
* A cancel is read before login, and also when the queue or the number of connections is full. The server answers nothing and closes the connection. A wrong secret is ignored, and secrets are compared in constant time.
* It cancels a statement that is running or waiting in the queue. An idle session is never disturbed.
* If the server part names another live server, the request goes into that server's [mailbox](storage.md#key-layout), which its owner watches. A server passes on only a limited number at a time and drops the rest. A request is passed on once.
* A server takes a free number in one transaction when it starts, and gives it up when it stops. A number whose heartbeat has stopped may be taken again. That is safe, because the secret of an old session does not match. In Milestone 1, without storage, the number is a setting.
* `pg_cancel_backend()` and `pg_terminate_backend()` use the same way. The server that receives the call checks the rights.

## Sources

* FoundationDB 8.0 Release Notes & Known Limitations: https://apple.github.io/foundationdb/known-limitations
* FoundationDB Large Values Guidance: https://apple.github.io/foundationdb/largeval.html
* FoundationDB Record Layer Paper: https://arxiv.org/pdf/1901.04452
* `fdbgo` (Pure-Go FDB 7.3 client — architectural reference for Scope 2): https://github.com/apple/foundationdb / https://fdb.dev

# FoundationDB

What FoundationDB 8.0 gives us, what it does not allow, and how Tenax talks to it.

Related: [transactions.md](transactions.md#unknown-commits) for what we do with unknown commit results, [ADR-0009](decisions/0009-all-data-in-foundationdb.md) for why Tenax builds on it.

## Limits

These hold for FDB 8.0.1+ and API version 800. Verify exact numeric limits against the FoundationDB 8.0 "Known Limitations" documentation.

| Property / Limit | Value | Architectural Consequence for Tenax |
|---|---|---|
| Transaction duration | ~5 seconds | FDB retains ~5s of MVCC version history. Transactions open longer fail with `transaction_too_old`. Long bulk loads and index builds cannot run inside a single FDB transaction. |
| Transaction write size | 10 MB | One atomic transaction cannot exceed 10 MB of mutations. The limit is 10,000,000 bytes and also counts conflict-range keys. FDB recommends staying under 1 MB, so batch jobs target about 1 MB per transaction. Transactions reject >10 MB; only [opted-in `COPY`](transactions.md#limits-and-copy) and Phase 2 online DDL chunk across transactions. |
| Key size | 10 kB | Indexed key values have an enforced size ceiling. |
| Value size | 100 kB | Large rows are transparently chunked across adjacent KV entries. |
| Optimistic concurrency | Conflict detection at commit | FDB does not block on row locks; conflicting transactions abort at commit with `not_committed` → SQLSTATE `40001`. |
| No storage-layer compute | KV reads only | All filtering, projection, and aggregation happen in SQL nodes; pipelined concurrent batch reads are critical. |
| Unknown commit outcome | `commit_unknown_result`, `transaction_timed_out`, `cluster_version_changed` | Commit status is ambiguous after any of these. `libfdb_c` makes sure the original commit is no longer in flight only before returning `commit_unknown_result`; after the other two it **may still commit later**. Requires idempotency markers, an abort fence, and fail-closed GC ([unknown commits](transactions.md#unknown-commits)). |
| Automatic idempotency | "In development and not ready for general use" in 8.0.1 | Not used. Tenax keeps its own [markers](transactions.md#unknown-commits). |
| FDB 8.0 upgrades leveraged | API 800, C++20 `fdbserver`, `range_digest`, Bulk Dump/Load, gRPC `ControlService` | Leaner `fdb_c.h` surface (deprecated multitenancy/metaclusters/blob granules removed), cleaner simulator builds without the legacy Flow transpiler, and partition-independent storage fingerprinting for Phase 3 backup verification. |

## The client

Records: [ADR-0041](decisions/0041-two-foundationdb-clients.md), [ADR-0001](decisions/0001-fdb-callbacks.md)

Tenax first uses FoundationDB's C client, and later one written in Blood.

* **Phase 1, `tenax-fdb-ffi`:** Thin (~1k–2k LOC) FFI wrapper around `libfdb_c` (FDB 8.0.1+, API version 800) so Phase 1 ships rapidly on Apple's battle-tested client. A small C callback writes an `eventfd` per open transaction, and the task waits on it through `std.sys.Poll`.
* **Never one waiting task per client, read or lock.** In Blood 0.0.22 every waiting task holds an operating system thread, and a process stops at 512 of them on 32 CPUs (256 on small machines); past that, all other tasks stop too. So one task starts many reads and then waits for them, a few tasks watch all idle client connections, and the number of open transactions has a hard limit. This is the *thread rule*.
* **Read versions are never kept or shared by Tenax.** `libfdb_c` already fetches one read version for all transactions that ask at the same time, as long as the process uses one database object. FDB's read version cache (`use_grv_cache`) stays off: it can miss what another server committed in the last 100 ms, which breaks [strict serializability](decisions/0026-always-strictly-serializable.md). `tenax-fdb-wire` must follow the same rule: a fetched version may only be given to transactions that were already waiting when the fetch began.
* **Phase 2, `tenax-fdb-wire`:** Pure-Blood FDB 8.0.x wire protocol client (~8k–15k LOC) built over `needs { Net, Clock, Tasks }`, eliminating `libfdb_c` C++ callback threads and unlocking TCP-level `SimNet` DST. Because `fdbgo` targets the older FDB 7.3 protocol, use `fdbgo` and `libfdb_c` for high-level client architecture (coordinator discovery, cluster-file parsing, location caching, GRV/commit proxy routing, retry loops), while deriving exact binary RPC framing from FDB 8.0.x source and verifying it continuously via differential PBT against `tenax-fdb-ffi`.
* **Permanent oracle & fallback:** Retain `tenax-fdb-ffi` permanently behind a runtime configuration flag and as the differential test oracle for `tenax-fdb-wire`. `tenax-fdb-ffi` stays the default until every Milestone 10 gate passes; switching the default is an owner decision.
* **Explicitly excluded:** Rewriting `fdbserver` itself in Blood is out of scope. The plan calls the C client Scope 1, the Blood client Scope 2 and this Scope 3.

## Overload

Record: [ADR-0088](decisions/0088-bounded-statement-queue.md)

An overloaded server refuses work early instead of doing all of it slowly.

* **One queue.** At most `tenax.max_running_statements` run at a time, clearly fewer than the limit of the [thread rule](#the-client). Others wait in a queue that is limited in length and in time. They wait **before** the read version is fetched, as data and not as waiting threads.
* **Order.** Statements of open transactions come before new transactions. `COMMIT`, `ROLLBACK` and the resolver of [unknown commits](transactions.md#unknown-commits) do not wait in the queue.
* **Every wait has an end** and can be cancelled: the queue, the read version, reads, the client's socket. A commit that was sent is the exception. It is never reported as cancelled (`57014`), because it may still succeed. It is resolved as an [unknown commit](transactions.md#unknown-commits).
* **Memory** is reserved from a server-wide budget before it is used. If there is not enough, the statement that asks fails, not the server.
* **Retries** happen in one place, with a limit, random pauses and a budget per server. When the budget is used up, the client gets the error.
* **Background work** (backfill, marker sweeper) runs with FDB's batch priority. The resolver of unknown commits does not, because FDB may stop batch work completely.
* **One at a time per server:** catalog reload, resolving unknown commits, and reserving a block of each sequence. Others wait for the result.
* **Refusing is cheap.** Refusals are counted, and only some of them are logged.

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

## Sources

* FoundationDB 8.0 Release Notes & Known Limitations: https://apple.github.io/foundationdb/known-limitations
* FoundationDB Large Values Guidance: https://apple.github.io/foundationdb/largeval.html
* FoundationDB Record Layer Paper: https://arxiv.org/pdf/1901.04452
* `fdbgo` (Pure-Go FDB 7.3 client — architectural reference for Scope 2): https://github.com/apple/foundationdb / https://fdb.dev

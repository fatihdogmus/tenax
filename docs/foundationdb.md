# FoundationDB

What FoundationDB 8.0 gives us, what it does not allow, and how Tenax talks to it.

Related: [transactions.md](transactions.md) for what we do with unknown commit results, [decisions/0001](decisions/0001-fdb-callbacks.md) for the measurements behind the thread rule.

## Guarantees & hard limits (FDB 8.0.1+ / API version 800)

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

## D18. Two-Stage FoundationDB Client Strategy (Scope 1 → Scope 2; Scope 3 Excluded)

* **Phase 1 — Scope 1 (`tenax-fdb-ffi`):** Thin (~1k–2k LOC) FFI wrapper around `libfdb_c` (FDB 8.0.1+, API version 800) so Phase 1 ships rapidly on Apple's battle-tested client. A small C callback writes an `eventfd` per open transaction, and the task waits on it through `std.sys.Poll`.
* **Never one waiting task per client, read or lock.** In Blood 0.0.22 every waiting task holds an operating system thread, and a process stops at 512 of them on 32 CPUs (256 on small machines); past that, all other tasks stop too (`docs/decisions/0001-fdb-callbacks.md`). So one task starts many reads and then waits for them, a few tasks watch all idle client connections, and the number of open transactions has a hard limit.
* **Phase 2 — Scope 2 (`tenax-fdb-wire`):** Pure-Blood FDB 8.0.x wire protocol client (~8k–15k LOC) built over `needs { Net, Clock, Tasks }`, eliminating `libfdb_c` C++ callback threads and unlocking TCP-level `SimNet` DST. Because `fdbgo` targets the older FDB 7.3 protocol, use `fdbgo` and `libfdb_c` for high-level client architecture (coordinator discovery, cluster-file parsing, location caching, GRV/commit proxy routing, retry loops), while deriving exact binary RPC framing from FDB 8.0.x source and verifying it continuously via differential PBT against `tenax-fdb-ffi`.
* **Permanent oracle & fallback:** Retain `tenax-fdb-ffi` permanently behind a runtime configuration flag and as the differential test oracle for `tenax-fdb-wire`. `tenax-fdb-ffi` stays the default until every Milestone 10 gate passes; switching the default is an owner decision.
* **Explicitly excluded (Scope 3):** Rewriting `fdbserver` itself in Blood is out of scope.

## Sources

* FoundationDB 8.0 Release Notes & Known Limitations: https://apple.github.io/foundationdb/known-limitations
* FoundationDB Large Values Guidance: https://apple.github.io/foundationdb/largeval.html
* FoundationDB Record Layer Paper: https://arxiv.org/pdf/1901.04452
* `fdbgo` (Pure-Go FDB 7.3 client — architectural reference for Scope 2): https://github.com/apple/foundationdb / https://fdb.dev

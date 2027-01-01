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

**One stateless process to spare.** Run at least one stateless process more than the database has `commit_proxies` (3 by default), or nobody may be able to commit for up to half a minute after the cluster controller is lost. Its successor first waits for the full number. If it has seen more than five connections to the lost process close within 30 seconds, it does not count that process again until the oldest of them is 30 seconds ago, and each time the process reports back, the wait begins anew.

## The client

Records: [ADR-0030](decisions/0030-two-foundationdb-clients.md), [ADR-0001](decisions/0001-fdb-callbacks.md)

Tenax first uses FoundationDB's C client, and later one written in Blood.

* **Phase 1, `tenax-fdb-ffi`:** Thin (~1k–2k LOC) FFI wrapper around `libfdb_c` (FDB 8.0.1+, API version 800) so Phase 1 ships rapidly on Apple's battle-tested client. A small C callback writes an `eventfd` per open transaction, and the task waits on it through `std.sys.Poll`.
* **Never one waiting task per client, read or lock.** In Blood every waiting task holds an operating system thread, and a process stops at 512 of them on 32 CPUs (256 on small machines); past that, all other tasks stop too. So one task starts many reads and then waits for them, a few tasks watch all idle client connections, and the number of open transactions has a hard limit. This is the *thread rule*.
* **Read versions are never kept or shared by Tenax.** `libfdb_c` already fetches one read version for all transactions that ask at the same time on the same network thread. FDB's read version cache (`use_grv_cache`) stays off: it can miss what another server committed in the last 100 ms, which breaks [strict serializability](decisions/0015-always-strictly-serializable.md). `tenax-fdb-wire` must follow the same rule: a fetched version may only be given to transactions that were already waiting when the fetch began.
* **Several network threads.** `libfdb_c` does all its work on one thread, and with many clients that thread is full long before the machine is. So `tenax-fdb-ffi` [loads the library several times](../pkg/fdb-ffi/README.md#several-network-threads), and each copy has its own thread. FoundationDB's own option for this, `client_threads_per_version`, takes every answer through one more thread.
* **Phase 2, `tenax-fdb-wire`:** Pure-Blood FDB 8.0.x wire protocol client (~8k–15k LOC) built over `needs { Net, Clock, Tasks }`, eliminating `libfdb_c` C++ callback threads and unlocking TCP-level `SimNet` DST. Because `fdbgo` targets the older FDB 7.3 protocol, use `fdbgo` and `libfdb_c` for high-level client architecture (coordinator discovery, cluster-file parsing, location caching, GRV/commit proxy routing, retry loops), while deriving exact binary RPC framing from FDB 8.0.x source and verifying it continuously via differential PBT against `tenax-fdb-ffi`.
* **Permanent oracle & fallback:** Retain `tenax-fdb-ffi` permanently behind a runtime configuration flag and as the differential test oracle for `tenax-fdb-wire`. `tenax-fdb-ffi` stays the default until every Milestone 10 gate passes; switching the default is an owner decision.
* **Explicitly excluded:** Rewriting `fdbserver` itself in Blood is out of scope. The plan calls the C client Scope 1, the Blood client Scope 2 and this Scope 3.

## The capability `KvStore`

Records: [ADR-0057](decisions/0057-one-read-queue-per-statement.md), [ADR-0061](decisions/0061-renew-the-snapshot.md), [ADR-0063](decisions/0063-the-tape-orders-the-simulation.md)

`pkg/storage/kv/kv.blood` declares what Tenax asks of a store. `tenax-fdb-ffi` provides it with a real cluster, `SimKvStore` in memory. Both follow these rules, and `testkit store` [compares them](../testkit/README.md#the-simulated-store-against-foundationdb).

* **A transaction is a `linear` value.** `begin` makes it, and `commit` or `cancel` uses it up, also when they fail. So nothing can be done with a transaction whose commit is under way or over. Only a store may call `Transaction.open`, `Transaction.open_knowing` and `Transaction.close`, and `open` and `close` of `Watcher`. They are public because Blood lets no other package make or take apart a `linear` value.
* **`begin` fetches the read version,** or takes the one it is given in `at`. With a version it fetched, it also returns the value of `METADATA_VERSION_KEY` at that version, without another wait. A given version is not checked before the first read or the commit. FoundationDB's client refuses to read at a version older than the oldest one its process has fetched itself, with 1007. So a process must have begun one transaction without `at` before it can use `at`. Reads in `early` are sent together with the request for the version, and their answers are taken like any other. This saves a prepared statement one of its two waits: its plan says what it will read, and if the plan turns out to be old, the early answers are dropped.
* **Every transaction ends.** `timeout_ms` counts from `begin`, and afterwards everything but `Read.Size` fails with 1031. 0 counts as 1, because FoundationDB would take it as "never".
* **Reads are started and then waited for.** `start_read` never waits. `wait_answer` waits for any answer and returns it with the caller's tag, `take_answer` returns one only if it is there already. Answers come in any order. Both return nothing if no read is open. A read that fails is an answer too.
* **`stop_read` stops every open read with that tag.** Its answer never comes. The read itself goes on, so the commit waits for it, fails with its error and counts it as read for conflicts, unless it is a snapshot read. So a stopped read over a key that waits for its versionstamp makes the commit fail with 1036, and one at a version that is too old with 1007.
* **A range is read in portions.** A portion ends at `max_rows`, at `max_bytes` or at the end of the range. 0 means no limit, and at least one limit is needed (2210). `has_more` says that a limit ended it. The next portion begins behind the last key, or ends at it if `is_reverse`. Only the part up to the last returned key counts as read.
* **Writes never fail at once.** A refused `set`, `clear`, `clear_range`, `mutate` or `add_conflict` makes every later read and the commit fail with its error, the first one if there are several.
* **`commit` waits for the open reads,** and drops their answers. If any read of the transaction failed, the commit fails with the same error, except 1101. It returns the version and the 10-byte versionstamp, or nothing if there was nothing to commit.
* **A failed commit says whether it may have happened.** `KvError.commit_outcome` puts every error code into `NotCommitted` or `Unknown`, and a code it does not know is `Unknown`. After 1021 the commit has happened or never will. After any other unknown error it can still happen later.
* **Conflicting ranges** come with the error 1020 if `reports_conflicts` was set.
* **`METADATA_VERSION_KEY`** can be read like any key, and written only by `SetVersionstampedValue`. No other key from `\xff` on can be used. What a store answers for keys from `\xff\xff` on, FoundationDB's special keys, is not defined.
* **A watch belongs to a `Watcher`,** which is one place to wait for many keys. It begins to watch when its transaction has committed, also if that wrote nothing, and reports once. It may miss a value that changed and changed back. If its transaction does not commit, it reports an error.
* **Set a watch in a transaction that does not write the same key.** If the transaction writes another value to it, the watch reports at once, before the commit. A watch also reads its key, so a writing transaction can fail with 1020 because of it. FoundationDB allows 10,000 watches per process, and one more reports 1032.
* **If the task's scope is cancelled,** every wait ends: open reads answer 1101, `begin` fails with 1101, and `wait_change` returns nothing. A read that answered 1101 goes on like a stopped one, and its 1101 does not make the commit fail. A commit that was sent fails with an unknown error.
* **`Interruptible` does the same for one piece of work.** This layer over a store takes a `storage.Interrupts` and the key of the job that waits. Another task may interrupt that key, or its deadline passes, and `begin`, `wait_answer` and `commit` then end as if the scope were cancelled. A wait looks for this every 20 ms at the latest, and exactly at the deadline. The cause that came first stays. Work that must not be interrupted, such as a `COMMIT`, is shielded. A wait without this layer looks at nothing but its scope, and `wait_change` always does.
* **Every loop that waits by the clock asks `is_interrupted`** before each pause: a retry, or a wait for something that another task does. It is the only question for all causes, so nobody asks `scope_cancelled` where a `KvStore` is at hand. A test layer that replaces a wait and stands below `Interruptible` must replace `begin_unless`, `wait_answer_unless` or `commit_unless`.
* **A transaction is used by one task at a time.** Three codes are Tenax's own: -1 if too many transactions are open, -2 if the system has no file descriptor left, and -3 if FoundationDB's client library cannot be loaded.

**`storage.ShardMap`** tells where FoundationDB keeps its data: `shards()` lists the shards in key order, `holders()` the addresses of the storage servers for keys, `sizes()` estimates the bytes in ranges, and `cluster_status()` returns the status JSON. It reads FoundationDB's special keys (`\xff\xff/...`), which `KvStore` leaves undefined. The list of shards lives under `\xff\xff/metrics/data_distribution_stats/` and must be read whole: a range that starts inside a shard returns nothing for that shard. Its sizes are estimates calculated from samples, not exact byte counts.

### Surprises

What FoundationDB 8.0.1 does although one would not expect it. `SimKvStore` does the same, and `testkit store` compares it.

* **A read conflict that comes after the write is dropped.** `add_conflict(.Read)` does nothing for keys that the transaction has already set or cleared, also with `SetVersionstampedValue`, and a read of a set or cleared key does not count either. So add the conflict **before** the write if nobody else may change the key. After only `Add` or `ByteMax` it does count.
* **A stamped key brings the read conflict back.** `SetVersionstampedKey` hides every key that it may still become. For those keys the client forgets what the transaction wrote before, so a later `add_conflict(.Read)` counts again. The writes themselves are kept.
* **A read of an inverted range returns no rows,** without an error. `clear_range` and `add_conflict` fail with 2005. A `Span` whose `end` is empty is inverted. It does not mean "no upper end".
* **A key that is too long is not always an error.** Only writing it fails, with 2102. Reading it finds nothing, and clearing it does nothing.
* **A read without any limit fails first.** 2210 comes even before the error of an earlier refused write, and does not stop the transaction.
* **A read at a version in the future takes a second,** and then fails with 1009. For that second it keeps one of the few places for reads on the storage server, also after it was cancelled. 1,600 of them delayed all other reads by about 20 seconds.
* **A transaction with a version in the future can clear its own stamped keys.** The client sends a part of an earlier `clear_range` again behind the stamped keys, up to the lowest stamp that it expects from the read version. If the commit gets a lower one, a key can be lost. Tenax never begins in the future, so the judge of the simulated store leaves this case out.
* **The version zero** is accepted by `begin`, and everything after it fails with 2011.
* **A key that waits for its versionstamp cannot be read.** A read that touches it fails with 1036, and so does a range that could contain it.
* **The size of a transaction** grows with its reads, but only when they have ended.
* **On an idle cluster a version lives longer than five seconds.** Without commits the version moves on only every two seconds or so. A snapshot can then be read for up to about seven seconds, and a new one can already be two seconds old. `SimKvStore` does not do this: its versions always grow evenly.
* **The metadata version is already there.** The client receives the value of `\xff/metadataVersion` with every read version it fetches, and with every commit of its own that wrote something, and remembers the last 1,000 of those versions. So a transaction that fetched its own read version gets this key at once, also when every other key gives 1007. One with a version given in `at` gets it that way only if its process still remembers that version; otherwise it is a normal read. The value is always the one at the transaction's read version, so an answer does not show that the transaction is still young enough for other reads or for a commit.

## Overload

Record: [ADR-0053](decisions/0053-bounded-statement-queue.md)

An overloaded server refuses work early instead of doing all of it slowly. This section holds the rules. [server.md](server.md) says how the program follows them, with every setting and its default.

* **One queue.** At most `tenax.max_running_statements` run at a time, clearly fewer than the limit of the [thread rule](#the-client). Others wait in a queue that is limited in length and in time. They wait **before** the read version is fetched, as data and not as waiting threads.
* **Order.** Statements of open transactions come before new transactions. `COMMIT`, `ROLLBACK` and the resolver of [unknown commits](transactions.md#unknown-commits) do not wait in the queue.
* **Every wait has an end** and can be cancelled: the queue, the read version, reads, the client's socket. A cancel request, `statement_timeout`, a lost client and the end of the shutdown time all end a wait for FoundationDB in [the same way](#the-capability-kvstore), within about 50 ms. A commit that was sent is the exception. It is never reported as cancelled (`57014`), because it may still succeed. It is resolved as an [unknown commit](transactions.md#unknown-commits).
* **Memory** is reserved from a [server-wide budget](server.md#the-memory-of-statements), for the parser before it starts, for rows after each batch. If there is not enough, the statement that asks fails, not the server.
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
| Starting: no server number, catalog not loaded or format version not checked | `57P03` |
| The server number may belong to another server by now | `57P03`, only for new clients |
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
* A server takes a free number in one transaction when it starts, and gives it up when it stops. A number whose heartbeat has stopped may be taken again. That is safe, because the secret of an old session does not match. How this works, with all times, is in [server.md](server.md#the-server-number).
* `pg_cancel_backend()` and `pg_terminate_backend()` use the same way. The server that receives the call checks the rights.

## Sources

* FoundationDB 8.0 Release Notes & Known Limitations: https://apple.github.io/foundationdb/known-limitations
* FoundationDB Large Values Guidance: https://apple.github.io/foundationdb/largeval.html
* FoundationDB Record Layer Paper: https://arxiv.org/pdf/1901.04452
* `fdbgo` (Pure-Go FDB 7.3 client — architectural reference for Scope 2): https://github.com/apple/foundationdb / https://fdb.dev

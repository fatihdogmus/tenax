# tenax-fdb-ffi

A real FoundationDB cluster behind `storage.KvStore`, through FoundationDB's own C client `libfdb_c` 8.0.1 with API
version 800. What the store promises is in
[docs/foundationdb.md](../../docs/foundationdb.md#the-capability-kvstore). The only C code is `shim.c`.

```blood
provide { fdb_ffi.Fdb, std.sys.Poll.Live, fdb_ffi.FdbStore(library, cluster, fdb_ffi.FdbSizes {}) } { .. }
```

`library` is the path of `libfdb_c.so`, and `cluster` is the text of a cluster file.

- FoundationDB can be started once per process, and never again after it was stopped. So a process builds `FdbStore`
  once. A second one fails with 2201.
- The layer owns the database objects and the threads that `shim.c` creates, which run FoundationDB's network loops.
  All of them end with the layer, also if no cluster ever answered. If the program ends without that, they end with it.
- The network threads block every signal, so a signal to the process always reaches a thread that expects it.
- The library is opened with `dlopen` and not linked. Tests without host effects run in a temporary directory, where a
  relative run path finds nothing, so linking would break every package that depends on this one. If the file or one
  of its functions is missing, the layer fails with -3. The library is never closed, because its threads and
  destructors may still use it.

## Several network threads

`FdbSizes.network_threads` says how many copies of the library are loaded. Each copy has its own network thread, its
own connections and its own database object. It costs about 16 MB of memory.

- The system loads a file only once. So every copy but the first is made in memory (`memfd_create`) and loaded from
  there. All of them stay open until the last one is loaded, because the loader knows a library by its name, and the name
  of a closed copy would be used again.
- **A transaction belongs to one copy** from `begin` to its end. A request remembers the copy that made its future,
  because a `Watcher` waits for futures of several.
- **A copy is used when those before it are busy,** that is, when each has `SHARE_ONE_THREAD` open transactions. If all are, the one
  with the fewest is taken. Requests of one copy share packets, so spreading a few transactions over many copies costs more
  than it brings.
- **A copy refuses a version that is older than all that it has fetched itself,** with 1007, and one that has fetched none
  refuses all. So a transaction with a given version goes to a copy that has fetched one at least as old.

## Changed knobs of the client

`set_knobs` changes two internal settings of FoundationDB's client. Check them again when its version changes.

- `run_loop_profiling_interval=0`: otherwise the client blocks and unblocks a signal in every turn of its loop, for a
  profiler that never runs in a client.
- `grv_batch_timeout=0`: otherwise the client holds a request for a read version back, so that others can join it. With
  few clients that is a good part of a short statement. Each transaction then sends its own request. With many clients,
  waiting did not make anything faster. Holding new requests back in `shim.c` while one is under way, so that they share
  the next one, brought no clear gain either.

## Waiting

- Each open transaction and each `Watcher` has one `inbox` in C, with one `eventfd`, its bell. FoundationDB calls
  `on_ready` on its network thread when a read ends. That moves the read from the list `open` to the list `done`, and
  rings the bell unless it has rung since `done` was last empty. The task waits for the bell through `std.sys.Poll`. So one
  task waits for any number of reads, and taking an answer looks at the first entry only.
- During `begin` the bell rings only for the last answer. The read version, the metadata version and the reads in
  `Begin.early` are asked for together, so the task wakes up once for all of them. `begin` does not wait for the early
  reads if it finds the version and the metadata before them, and from its end on every answer rings again.
- Nothing rings the bell for an [interruption](../../docs/foundationdb.md#the-capability-kvstore). A wait that can be
  interrupted ends its poll at the latest after the time that `storage.Interrupts.patience` allows, and asks again. Every
  other wait polls without an end.
- The bell is registered with `.Edge` and never read. Each ring is a new event, so nothing is missed. A ring for an
  answer that was already taken only makes the task look once more.
- An open transaction uses up to three descriptors: the bell, the `epoll` of its poller, and one that Blood opens when a
  task waits inside a scope. 400 open transactions need about 1,200, which is more than the usual soft limit of 1,024.
  When the transaction ends, its `inbox` is emptied and kept with its descriptors for the next one, because opening and
  closing them costs more than a read. At most `MOST_SPARE` are kept, and only those whose callbacks have all come. All
  others are closed. If there are no descriptors left, `begin` and `open_watcher` fail with -2.
- `FdbSizes.open_transactions` limits the transactions, not the watchers.
- A transaction and a watcher are each used by one task at a time. Other tasks may call `watch` for a watcher that a
  task is waiting on.

## Lifetimes

- The `id` of a `Transaction` or a `Watcher` is the address of its `inbox`. Both are `linear`, so nothing can use the
  address after it was closed. The next transaction may get the same address.
- The `inbox` counts the callbacks that are still to come. FoundationDB calls each one exactly once, also for a future
  that was destroyed. The memory is freed by whoever comes last: `close`, or the last callback.
- A read that is no longer wanted is marked as dropped under the lock, and then its future is destroyed. Its callback
  frees the entry and does not ring. The bell is closed under the same lock, when no read is left that could ring.
- The poller of an `inbox` is closed before the `inbox`. Otherwise another task could get the same address from the
  allocator and lose its poller to this one.
- `shim.c` never calls FoundationDB while it holds the lock, because FoundationDB may run a callback inside
  `fdb_future_set_callback` or `fdb_future_destroy`.
- When the network stops before the last callbacks have come, they never come. Then a few small entries stay allocated,
  but no descriptor stays open.

## Commits and errors

- The future for the versionstamp is made before the commit, because FoundationDB asks for that order. It is waited for
  only if there is a commit version.
- After 1020 the conflicting ranges are read from `\xff\xff/transaction/conflicting_keys/` of the same transaction. If
  that fails, the error is still 1020, without ranges.
- A commit whose scope is cancelled, or that is interrupted, fails with 1101, which counts as unknown: it may still happen.
- `fdb_transaction_add_conflict_range` is the only write that reports its error at once. `shim.c` then clears the same
  impossible range, so that the error shows in the next read or the commit, as for every other write.
- Keys and values longer than 1 MiB are cut to that length on the way to FoundationDB, which refuses them anyway (2102,
  2103).
- FoundationDB's own error numbers are passed on. There is no retry loop and no cache of read versions.
- `shim.c` stops the process if it has no memory, or if the network loop cannot run. There is no way to go on then.

## The library

Download the client and its headers once before you build or test anything. Run this in `pkg/fdb-ffi/`, on x86-64 or arm64.
It needs `curl` and Clang.

```sh
curl --fail --location --remote-name-all \
  "https://github.com/apple/foundationdb/releases/download/8.0.1/libfdb_c.$(uname -m).so" \
  https://github.com/apple/foundationdb/releases/download/8.0.1/fdb-headers-8.0.1.tar.gz \
  https://raw.githubusercontent.com/apple/foundationdb/8.0.1/bindings/c/foundationdb/fdb_c_types.h
sha256sum --check --ignore-missing libfdb_c.sha256
mkdir -p libfdb_c/foundationdb
tar --extract --gzip --file fdb-headers-8.0.1.tar.gz --directory libfdb_c/foundationdb
mv fdb_c_types.h libfdb_c/foundationdb/
mv "libfdb_c.$(uname -m).so" libfdb_c/libfdb_c.so
```

`fdb_c_types.h` comes from the source, because the archive with the headers lacks it. Git ignores the result.

The tests of this package need the library but no cluster. `store_client_problems` in `testkit/store/store_client.blood`
checks a store on a real cluster. It holds 408 transactions open, so it needs `FdbSizes { open_transactions: 416 }` or
more, and a limit of at least 2,048 open files.

After a change to `shim.c`, also run `ASAN_OPTIONS=detect_leaks=0 blood test pkg/fdb-ffi --asan`. With leak detection it always fails, because `libfdb_c`
frees little of its own memory when it stops. `--tsan` always fails too: it cannot see how `libfdb_c` hands a future to its own thread, so it calls each
first use of an entry in `on_ready` a race with the `calloc` that made it.

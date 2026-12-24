# 0001: Waiting for FoundationDB futures from Blood tasks

> Evidence behind [ADR-0001](../0001-fdb-callbacks.md), as written at the time. Numbers such as D12 are explained in
> [the table of old numbers](../README.md#the-old-numbers-d1-to-d18).

Status: accepted (prototype finding)

The code is in the Git history at commit `2c4d284`, in `prototype/`.

## Context

`libfdb_c` finishes its futures on its own network thread, which the Blood runtime does not know.
Milestone P asks whether Blood's task runtime can wait for them safely and efficiently.

**Answer: yes, up to about 500 waiting tasks per process.** A callback writes an `eventfd`, and the
waiting task polls it through `std.sys.Poll`, which lets other tasks run meanwhile. Every waiting
task still holds an operating system thread, and Blood 0.0.22 stops at 512 threads on 32 CPUs. Past
that limit all other tasks stop too, so a task must be able to wait for many futures. Idle client
connections count towards the same limit when each has its own task.

The prototype in `prototype/fdb_ffi/` compares these ways to wait:

| Way | What the callback does | How the task waits |
|---|---|---|
| `direct` | A Blood `@c_fn` writes the task's `eventfd` | `std.sys.Poll` |
| `eventfd` | A C function writes the task's `eventfd` | `std.sys.Poll` |
| `queue` | A C function adds to a completion queue with one `eventfd` | `std.sync.Semaphore`, released by one Blood "pump" task that polls the queue |
| `block` | None | `fdb_future_block_until_ready` on the task's thread |

## Evidence

Versions: Blood 0.0.22, FoundationDB 8.0.1 (client, server and headers), API version 800. Machine:
Linux x86-64, 32 CPUs, shared with other work.

### Measured

**Cost of a wait.** One operation creates a transaction with a known read version, starts its
gets, waits, copies the 100-byte values and destroys everything. "Waits" is the number of gets the
tasks try to keep outstanding. With batch 1, each task has one get at a time. With batch 16, a task
starts 16 gets and then waits for them one after another, so its latency is that of all 16. The
cluster is one `fdbserver` process in Docker on the same machine. CPU is user plus system time of
the whole client process, network thread included. Each run is a new process that counts for
2 seconds. The table shows the median and the range of 5 runs. No run had an error. The one-minute
load average was 12 to 19.

| Waits | Way | Batch | Gets/s | p50 µs | p99 µs | CPU ns/get | Threads | Really outstanding |
|---|---|---|---|---|---|---|---|---|
| 1 | direct | 1 | 2884 (2623-2936) | 318 (311-333) | 907 (806-1186) | 152223 (151744-169471) | 5 | 1 |
| 1 | eventfd | 1 | 2944 (2215-3120) | 307 (298-386) | 817 (745-1468) | 147664 (142698-196653) | 5 | 1 |
| 1 | queue | 1 | 2708 (2334-2801) | 343 (330-377) | 881 (842-1828) | 170095 (165543-193507) | 5 | 1 |
| 1 | block | 1 | 2785 (2309-3279) | 332 (273-373) | 879 (766-1217) | 218383 (194726-245819) | 5 | 1 |
| 16 | direct | 1 | 21419 (15284-23160) | 727 (663-891) | 1445 (1354-2908) | 64547 (60621-83819) | 19 | 16 |
| 16 | eventfd | 1 | 19309 (15089-20720) | 772 (722-914) | 1798 (1630-3116) | 69721 (67106-90788) | 19 | 16 |
| 16 | queue | 1 | 18863 (16634-20564) | 790 (726-858) | 1690 (1591-2715) | 68147 (63072-74809) | 20 | 16 |
| 16 | block | 1 | 20631 (16958-22507) | 747 (693-851) | 1560 (1426-2424) | 125010 (118774-133428) | 19 | 16 |
| 16 | eventfd | 16 | 23872 (21848-28288) | 621 (543-662) | 1471 (956-1727) | 22897 (19553-25383) | 5 | 16 |
| 64 | direct | 1 | 27194 (24942-31912) | 2249 (1963-2354) | 4393 (3026-5671) | 73563 (62492-75785) | 67 | 64 |
| 64 | eventfd | 1 | 28497 (22212-33980) | 2131 (1886-2692) | 4052 (3119-6343) | 69741 (58833-91304) | 67 | 64 |
| 64 | queue | 1 | 39585 (38878-41407) | 1541 (1468-1617) | 3214 (3153-3746) | 61319 (59182-66848) | 68 | 64 |
| 64 | block | 1 | 27780 (24312-34226) | 1025 (854-1294) | 2307 (1807-2997) | 122815 (116408-132387) | 35 | **32** |
| 64 | eventfd | 16 | 51936 (36544-56840) | 1106 (1014-1458) | 2787 (2335-5953) | 21425 (19121-24911) | 7 (7-8) | 64 |
| 256 | direct | 1 | 23776 (17299-27049) | 10602 (9485-14595) | 14293 (12487-22546) | 82760 (76329-97792) | 259 | 256 |
| 256 | eventfd | 1 | 26452 (19218-29885) | 9476 (8255-12988) | 13721 (12516-20420) | 78883 (70222-95112) | 259 | 256 |
| 256 | queue | 1 | 32698 (30243-46641) | 7655 (5283-8819) | 11542 (8651-12515) | 78704 (54466-81738) | 260 | 256 |
| 256 | block | 1 | 27318 (20854-30333) | 1029 (936-1342) | 2429 (1971-4438) | 125689 (122725-135707) | 35 | **32** |
| 256 | eventfd | 16 | 58472 (53872-72896) | 4033 (3319-4317) | 7884 (6026-13001) | 23994 (19212-24971) | 19 | 256 |
| 1024 | direct | 1 | 24716 (22362-26904) | 19903 (18355-22969) | 28661 (23837-34346) | 85655 (75638-88227) | 512 | **509** |
| 1024 | eventfd | 1 | 24288 (23736-26640) | 20730 (18430-21064) | 26865 (25884-29574) | 85649 (78378-89360) | 512 | **509** |
| 1024 | queue | 1 | 31844 (29885-32799) | 15667 (15234-16564) | 24270 (19839-28583) | 79660 (77055-85505) | 512 | **508** |
| 1024 | block | 1 | 27497 (25611-30874) | 1057 (890-1172) | 2252 (2040-2739) | 126162 (119325-129066) | 35 | **32** |
| 1024 | eventfd | 16 | 55320 (47600-57360) | 17651 (17325-21235) | 25744 (23326-34196) | 25019 (24815-28978) | 67 | 1024 |

* `direct` and `eventfd` cost the same: their ranges overlap at every point.
* `queue` gets 24 to 39% more gets per second than `eventfd` from 64 waits on. With batches of 16 at
  1024 waits the lead was 14% at the median of 5 alternating pairs, and one pair went the other way.
* `block` uses 1.5 to 1.8 times the CPU of `eventfd` from 16 waits on and never has more than 32
  gets outstanding. Its throughput still matches `eventfd`, because 32 outstanding gets already
  keep this cluster and client busy. Its latency leaves out the time a task waits for a free worker.
* Starting 16 gets together brings 1.8 to 2.3 times the throughput of single gets from 64 waits on,
  for about 30% of the CPU per get, and is the only variant that reached 1024.

The whole matrix was repeated later with a load average of 4 to 7. Throughput was mostly 2 to 25%
higher and every conclusion held: `queue` led `eventfd` by 26 to 31% from 64 waits on, `block` used 1.5
to 1.9 times the CPU of `eventfd` from 16 waits on, batches of 16 brought 1.8 to 2.6 times the
throughput (73,352 gets/s at 256 waits), and single gets again stopped at 508 or 509 outstanding.

**Do other tasks keep running?** Many tasks wait for FDB watches that nothing fires. Then 32 CPU
tasks start, one per worker. Each line gave the same result in 3 of 3 runs.

| Way | Waiting tasks | CPU tasks finished while all watches were pending |
|---|---|---|
| `block` | 64 | **0 of 32** in 3 s |
| `direct`, `eventfd`, `queue` | 64 | 32 of 32 in 81 to 102 ms (78 to 99 ms without watches) |
| `eventfd` | 480 | 32 of 32 in 101 to 108 ms |
| `eventfd`, `queue` | 1024 | **0 of 32** in 3 s |

`BLOOD_THREADS=1200` did not help (1 run): the pool grew to 510 workers but the process stayed at
512 threads, and no CPU task finished.

**Idle client connections use up the same threads.** The SQL node (`server`) was started for 600
clients, one task each, blocked in `std.sys.Net.accept` or `recv`. A number of connections were then
opened and left idle, and `psql` ran one `SELECT` (1 run each). The process had 512 threads
throughout.

| Idle connections | The `SELECT` |
|---|---|
| 0, 500, 505, 506, 507, 508 | answered |
| 509, 510, 520 | no answer; `psql` gave up connecting after 5 s |

**The whole path under load.** With 100 connection tasks and 90 `pgbench` clients, each inserting a
row and reading it back, the node completed 3,500 to 4,440 such pairs per second (3 runs of 8 s, no
errors). With the cluster stopped, every client got FDB error 1031 after 5 s, and the node worked
again once the cluster was back.

**Failures.**

| Case | Result |
|---|---|
| Future cancelled | The waiting task gets 1101, all four ways |
| Scope of the waiting task cancelled | `direct` and `eventfd` cancel the future and get 1101; the slot works again afterwards |
| No cluster, transaction timeout set | 1031, all four ways |
| No cluster, no timeout | The future stays pending (watched for 2 s) |
| Conflicting transactions | The second commit gets 1020 |
| Blood callback traps on the network thread | The whole process ends with exit status 101 |
| Network stopped while a wait is pending | `fdb_stop_network` returns 0 and the thread ends, but the callback never comes (watched for 2 s) |
| Network started again | `fdb_setup_network` gives 2009, `fdb_run_network` gives 2025 |

**What Blood refuses.** Each of these is a compile error:

* No std wake-up object can reach a callback as its argument: not `WaitFlag`, `Semaphore`, `Latch`,
  `Atomic`, `Waker`, `Shared<WaitFlag>` or `Ptr<WaitFlag>`. So a callback cannot wake a task
  directly and has to go through a file descriptor. Minimal example:

  ```blood
  namespace probe

  @repr(C)
  pub struct Cell { pub flag: std.sync.WaitFlag }

  @c_fn("probe_on_ready")
  pub fn on_ready(cell: Cell) { cell.flag.notify_all() }

  pub fn main() -> u8 { 0 }
  ```

  ```text
  rejected extern_signature: @export("probe_on_ready"): parameter 1 does not cross to C: a record
  crosses only when flat (scalars, bool, refined scalars, fixed arrays, flat records, nothing linear)
  ```

* A package cannot call `std.rt.enter_blocking`, the function std uses to lend a worker during a
  blocking call (`unbound_name`). So `block` cannot be repaired from outside std.
* A package without `ffi` cannot provide `std.os.Libc`. A layer that needs it would force the SQL
  server to declare `ffi`. `std.sys.Poll` has no such problem.
* Without `ffi`, only the body of `main` or a test can provide the FDB layer. No helper function can.
* A `main` that provides `std.sys.Host` is refused in a workspace member that another member depends
  on. So a benchmark cannot keep its `main` in the FFI package (hence `fdb_bench`).
* Manifest paths for headers and libraries must stay inside the package.
* A type marked `linear` is never `Shareable`. One that only contains linear parts can be.

### Read in source

Blood v0.0.22:

* The thread limit is `max(256, CPUs * 16)`, or less when the process or cgroup limit is lower
  (`std/rt/sync.blood:1544-1561`). Two threads are kept back (`:3044-3055`).
* `Poll.Live.wait` lends the worker (`std/sys/poll.blood:804-820`) and ends early when the task's
  scope is cancelled (`std/sys/poll/backend.blood:770-799`). For that it opens one more descriptor,
  so a slot can use three: its `eventfd`, its epoll queue and this one.
* `Semaphore.acquire` ignores cancellation. Blood's own tests list this as a known gap
  (`std/sync/semaphore_tests.blood:760-799`).

FoundationDB 8.0.1:

* A callback runs at most once, for a value or an error. It may run in the calling thread before
  `fdb_future_set_callback` returns (`documentation/sphinx/source/api-c.rst:274-280`).
* The future's lock is released before the callback runs (`flow/include/flow/ThreadHelper.h:525-553`).
* A cancel takes effect on the network thread, so the callback can still come after
  `fdb_future_cancel` returns (`ThreadHelper.h:437-450`).
* Blocking in a callback can deadlock the client (`api-c.rst:268`, `:280`).

### Not known

* Why `queue` is faster. It writes to an `eventfd` only when the queue was empty, which would save
  work on the network thread, but this was not profiled.
* Behaviour with a remote cluster or several `fdbserver` processes. Here client and server shared
  one machine.
* Whether later Blood versions lift the limit or stop using one thread per waiting task.
* Runs longer than a few seconds, and leaks.

## Recommendation

1. **Wait with one `eventfd` per open transaction, written by a small C callback** (`eventfd`). The
   prototype's `KvStore` layer does this.
2. **Let one task start many gets and then wait for them.** This matters more than the choice of
   callback, for both throughput and the thread limit.
3. **Keep the number of tasks that wait at the same time well below the thread limit.**

`queue` is faster for single gets. It is not the first choice because it needs a pump task that every
program must start and stop, and its waiting tasks cannot be cancelled. Both hide behind the same
`Waits` type, so it can replace `eventfd` if the network thread turns out to be the bottleneck.

`direct` works and costs the same, but a trap in Blood code on the network thread would end the
process, and it only saves a few lines of C. `block` is ruled out because it stops all other tasks.

## Consequences

For `tenax-fdb-ffi` in Milestone 2:

* `KvStore` needs a way to start several reads before waiting. The prototype's interface reads one
  key at a time and cannot do this.
* The lock waits planned after v1.0 ([long-transactions.md](../../future/long-transactions.md)) use FDB watches. With one task per wait, about 500 blocked
  transactions would stop the whole SQL node. One task has to watch for many transactions.
* A task per client connection limits a node on 32 CPUs to about 500 clients, idle ones included, and
  fewer on a smaller machine. The server has to watch idle connections from a few tasks with
  `std.sys.Poll`, and give a connection a task only while it runs a statement.
* The number of open transactions needs a hard limit, and the server needs enough file descriptors
  for it.
* Every transaction needs a timeout. FDB sets none by default.
* `begin` must fetch the read version. Otherwise FDB takes the snapshot at the first read, and the
  store behaves differently from the simulated one.
* Never reuse a wait slot before its callback has come. After a cancel, wait for the callback first.
* Stop the network only when no task waits, once per process, and wait for its thread to end.
* Public functions and layers must not need `std.os.Libc` or `std.os.EpollSys`.
* The build needs `LIBRARY_PATH`, or a copy of the library inside the package.
* The released header archive lacks `fdb_c_types.h`, which `fdb_c.h` includes. Take it from the source
  at the same tag.

## Reproduce

Run everything in `prototype/`. Fetch the client:

```sh
mkdir -p third_party/fdb/include/foundationdb
curl --fail --location --output third_party/fdb/libfdb_c.so https://github.com/apple/foundationdb/releases/download/8.0.1/libfdb_c.x86_64.so
curl --fail --location --output third_party/fdb/fdb-headers.tar.gz https://github.com/apple/foundationdb/releases/download/8.0.1/fdb-headers-8.0.1.tar.gz
curl --fail --location --output third_party/fdb/include/foundationdb/fdb_c_types.h https://raw.githubusercontent.com/apple/foundationdb/8.0.1/bindings/c/foundationdb/fdb_c_types.h
tar -xzf third_party/fdb/fdb-headers.tar.gz -C third_party/fdb/include/foundationdb
sha256sum third_party/fdb/libfdb_c.so third_party/fdb/fdb-headers.tar.gz third_party/fdb/include/foundationdb/fdb_c_types.h
```

| File | SHA-256 |
|---|---|
| `libfdb_c.so` | `3934e236a33297c8d3a6b7cf3768c96c79df32c7303b459b48fd9183fe85f8fd` |
| `fdb-headers.tar.gz` | `a176e9dde97139f3ddcc14763e09b779a3e9fd21d375e360abcf45ff22c5734a` |
| `fdb_c_types.h` | `0efd0e813d313df23a730ae10a668e64eb303c1454980c58da5ac9814fb2f11f` |

The image is `foundationdb/foundationdb:8.0.1`, digest
`sha256:8ee19baa1a9f8232d52423971901a0e72e9910aa05f2a3130813cef86fe5e569`.

Start the cluster and configure it once:

```sh
docker compose up -d
docker compose exec -T fdb fdbcli --exec "configure new single ssd" --timeout 30
```

Check, test, build and measure. Run the benchmark commands one at a time, because they share keys:

```sh
blood check
blood lint
LIBRARY_PATH=third_party/fdb LD_LIBRARY_PATH=third_party/fdb blood test fdb_ffi
LIBRARY_PATH=third_party/fdb blood build fdb_bench.main --release -o build/fdb_bench
export LD_LIBRARY_PATH=third_party/fdb
build/fdb_bench load
build/fdb_bench gets
build/fdb_bench gets-one queue 1024 16
build/fdb_bench starve block 64
build/fdb_bench starve eventfd 1024
build/fdb_bench trap
build/fdb_bench stop
```

Without a cluster, `blood test fdb_ffi --skip-tag cluster` runs the tests that need only the client
library. The others fail; they are never skipped silently.

Remove the cluster and its data:

```sh
docker compose down -v
```

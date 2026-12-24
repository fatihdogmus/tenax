# 0004: Running Tenax inside FoundationDB's simulator

> Evidence behind [ADR-0004](../0004-fdbserver-simulator-bridge.md), as written at the time. Numbers such as D12 are explained in
> [the table of old numbers](../README.md#the-old-numbers-d1-to-d18).

Status: accepted (prototype finding)

The code is in the Git history at commit `2c4d284`, in `prototype/`.

## Context

Milestone 10 wants Tenax's SQL code to run inside `fdbserver`'s own deterministic simulator, so that
FoundationDB's fault injection (Buggify) tests both together. The simulator has one thread and one
event loop, and a workload may never block. Tenax's engine is written in direct style: `KvStore.get`
returns a value, and there is no `async` in Blood. Milestone P asks whether Blood code can run there
at all, and how the two styles meet.

**Answer: yes.** Blood code built with `--emit staticlib`, linked with a C shim into a shared library,
runs in the unmodified, released `fdbserver` 8.0.1. It keeps its direct style and the simulator stays
deterministic. `fdbserver` does not have to be built from source.

## Evidence

Versions: FoundationDB 8.0.1 (tag commit `9aaa93799b2b897c518ce6ffc91d8ed129c9a6d4`), Blood 0.0.22
(`22a8a91f`), clang 21.1.8. Machine: Linux x86-64, 32 CPUs, shared with other work.

### Bridges compared

In every bridge Blood posts a request, the simulator's own stack makes the FoundationDB call, and the
future's callback hands the result back to Blood.

| Bridge | How Blood waits | Works | Blood runtime | Deterministic |
| --- | --- | --- | --- | --- |
| `thread` | its own OS thread; control is handed over strictly in turn | yes | safe: this is the embedding Blood supports | yes |
| `fiber` | its own stack (`ucontext`) on the simulator's thread, with the library's thread-local block swapped on every switch | yes | safe in every test, but relies on runtime internals | yes |
| `fiber_shared_tls` | the same without the swap | **no**, crashes | unsafe | not reached |
| `machine` | it does not: Blood is an explicit state machine | yes | safe | yes |

### Measured

The workload is in `prototype/fdb_ffi`. Each simulated client runs four Blood nodes. Each node makes 20
bank transfers between 10 shared accounts, written against the same `kv.KvStore` as the engine. The
check phase proves that the total is unchanged and that every transfer left its marker.

1. **FoundationDB's own C example** (`CWorkload.c`, unmodified) runs in the released binary: 6 clients
   passed, `Unseed: 95773`.
2. **Blood runs.** Seed 1: 6 clients, 24 Blood nodes suspended at the same time, 480 transfers, about
   1,400 real conflicts retried, invariant kept.
3. **Same seed, same run.** Seeds 1 and 5, each with Buggify off and on, were run twice for `fiber`,
   `thread`, `machine` and `fiber` with `scope`/`fork`. All 16 pairs have the same hash over every
   request, result and simulated time, and the same `Unseed`. The 16 pairs come from eight simulations,
   two per seed setting, and in each one the four variants ran one after another, so they are four
   independent comparisons and not 16. Seed 1 with the committed test file
   (`thread`, Buggify on) gives `event_hash=2ab392f81f8b3a39` and `Unseed: 1708` both times.
   The test file is an input like the seed: writing the same `libraryPath` as `..` instead of `../..`
   changed one run, and each spelling repeated exactly. Compare only runs of the same test file.
4. **Fibers and threads give the same run.** Seed 7 with Buggify on gives 21,759 events, hash
   `081cdf46e7b89f20` and `Unseed: 98589` on both. The operating system's scheduling of the threads
   leaves no trace in the run.
5. **A deliberate violation is found.** One node seeds its random numbers from the real clock at its
   sixth transfer. Two runs of seed 1 then differ in both checks: `Unseed` 30205 and 74840, hashes
   `cfbce9060073b38e` and `222d695cc5313451`. The bank invariant still passes, so **an invariant alone
   does not find nondeterminism**; the runs must be compared.
6. **Traps are contained** on a fiber, on a thread and on the simulator's own stack. The shim gets
   Blood's message with file and line, the other 23 nodes finish, and the run fails with exit status 1.
   Four runs with a trap were identical too.
7. **A stack overflow is not contained.** The guard page stops it, but the process dies with exit status
   139 and prints nothing, because nobody installs an alternate signal stack. Fibers and threads
   behave the same here.
8. **Without the thread-local swap** the fiber bridge crashes with a segmentation fault as soon as nodes
   interleave.
9. **Cancelled while suspended.** When the test times out, FoundationDB frees the workload while all
   nodes wait. Each gets `operation_cancelled`, unwinds through Blood's normal error path, and the
   simulation goes on to a clean consistency check. Seen with 24 of 24 nodes on fibers (seed 1) and
   20 of 20 on threads (seed 7, Buggify on).
10. **Killed while suspended.** FoundationDB's `Attrition` workload with `killSelf` kills the client it
    runs on (`sim_client_kill_test.toml`, `thread`, seed 1, Buggify on). Five clients died at simulated
    second 95.3 and the sixth at 102.2, during its transfers. All 24 nodes were suspended and all 24
    unwound; the simulation went on to second 114.9. Two runs were identical
    (`event_hash=e82c276008a4f393`, `Unseed: 5224`). Such a test always ends with exit status 1, because
    FoundationDB fails a test that loses a client, so the check phase does not run.
11. **`scope`/`fork`** works inside a suspended stack with `Tasks.Deterministic`; the forks run one
    after the other. Tried on fibers only.
12. **The bridge and the FoundationDB client do not fit in one package.** The prototype keeps both in
    `fdb_ffi`, because only two packages were allowed to declare `ffi` at the time ([architecture.md](../../architecture.md#packages)). Two things went wrong:
    - `blood test` keeps the `@export` functions of every FFI package a test depends on, in case C code
      calls them. Three of the seven tests of `server` did not link (`undefined symbol:
      tnx_sim_event`), because only the simulator's library defines what the exports call. Weak
      stand-ins that abort (`csrc/sim_absent.c`) solve it. `blood build` of the SQL node and the
      benchmark links without them. A small example that shows the failure was not found.
    - Blood builds no static library from a package whose manifest has `libs`: `static archive cannot
      embed a package's -l/-L/-framework/ld flags`. The SQL node needs `libs: ["fdb_c"]`. Naming the
      library in the C file with `#pragma comment(lib, ...)` is refused as well (`undeclared ELF
      .deplibs library`). So the simulator's library is built from a copy of the package without that
      section (see "Reproduce").
13. **Injected faults reach Blood and the invariant holds.** `sim_faults_test.toml` runs 50 transfers per
    node on `thread` next to FoundationDB's `RandomClogging` (twice), `Rollback` and `Attrition`
    workloads. Seeds 1 to 12 with Buggify on, two runs each: all 24 runs passed, and each pair has the
    same hash and `Unseed`. The number of clients, and so of transfers, depends on the seed.

    | Seed | Transfers | Other retries | Unknown results | Recovered commits | `event_hash` | `Unseed` |
    | ---: | ---: | ---: | ---: | ---: | --- | ---: |
    | 1 | 1,200 | 0 | 38 | 4 | `f9e7dbf1ef4d0354` | 80643 |
    | 2 | 1,200 | 53 | 28 | 0 | `f9bef30fb56c5d8e` | 27389 |
    | 3 | 1,000 | 0 | 26 | 3 | `96aa279bc1b57ced` | 55548 |
    | 4 | 1,600 | 11 | 55 | 7 | `89e82020a9d3fad3` | 96067 |
    | 5 | 1,400 | 18 | 36 | 1 | `b2d4ed89cd2506da` | 35921 |
    | 6 | 1,000 | 481 | 27 | 4 | `bfaed299440d87f8` | 92569 |
    | 7 | 1,000 | 34 | 16 | 1 | `13d8b049fce857ab` | 55421 |
    | 8 | 1,600 | 0 | 10 | 2 | `cee068defa7c9012` | 19390 |
    | 9 | 1,400 | 61 | 25 | 4 | `11c77cdcc0fabc0c` | 26041 |
    | 10 | 800 | 2 | 8 | 1 | `2fcafb42f2c96412` | 34201 |
    | 11 | 800 | 23 | 43 | 10 | `ff9f4e4c322c1779` | 40529 |
    | 12 | 1,000 | 9 | 12 | 1 | `1b98e6810a16bfaf` | 84951 |

    An unknown result is a commit that returned `commit_unknown_result` (1021). A recovered commit is a
    retry that found its marker, so the lost commit had succeeded and a blind retry would have moved the
    money twice. Every seed had unknown results; seeds 1, 3 and 8 had no other retries and seed 2 had no
    recovered commit. The other retries of seed 6 were `transaction_too_old` (1007),
    `grv_proxy_memory_limit_exceeded` (1078) and `transaction_rejected_range_locked` (1242).
    Seed 1 of `sim_test.toml` has only conflicts: no unknown results and no other retries.
14. **Cost.** Seed 1, Buggify on, one run at a time, 5 rounds that take each test once; the load average was 4
    to 12. *Empty* has no transfers, *standard* 480 and *large* 4,800, all committed. CPU is user plus
    system time. Median (min–max):

    | Test | Bridge | Real, s | CPU, s |
    | --- | --- | --- | --- |
    | empty | `thread` | 4.05 (3.66–5.54) | 3.50 (3.22–4.87) |
    | empty | `fiber` | 3.81 (3.56–5.10) | 3.40 (3.14–4.48) |
    | standard | `thread` | 9.65 (7.78–10.10) | 8.15 (6.72–8.79) |
    | standard | `fiber` | 7.44 (6.88–9.42) | 6.72 (6.27–8.45) |
    | large | `thread` | 48.81 (47.54–59.29) | 42.23 (41.01–50.99) |
    | large | `fiber` | 32.96 (32.38–42.29) | 30.91 (30.35–38.71) |

    - A run costs about 4 s before the first transfer, on either bridge.
    - A committed transfer costs about 9.3 ms on `thread` and 6.1 ms on `fiber` (the medians of *large*
      minus *empty*, divided by 4,800). That includes the retries after conflicts, about 3.3 per
      transfer, and the simulated cluster's own work during the longer run.
    - So `thread` adds about 3 ms per transfer: 2 s to a *standard* run and 16 s to a *large* one.

    Every *large* run on `thread` took longer than every one on `fiber`. Each hand-over costs
    context switches: 360,000 to 429,000 voluntary ones in a *large* run on `thread`, about 5,300 on
    `fiber`. At each size both bridges gave the same hash and `Unseed` in every run: `a3c8ef265cf4666a`
    and 83850, `2ab392f81f8b3a39` and 1708, `6bb6f235aee94d1c` and 53975.

### Read in source

FoundationDB 8.0.1:

- **The database handle dies early.** `ExternalWorkload.cpp:380`, `:395` and `:409` call `keepAlive` and
  drop the future it returns. Dropping the last future cancels the coroutine (`flow/include/flow/flow.h:864`,
  `flow/include/flow/CoroutinesImpl.h:175`), so the `FDBDatabase*` is freed when `setup`, `start` or `check` returns,
  not when the workload is done. The first version of the shim crashed in
  `fdb_database_create_transaction` for this reason. A transaction holds its own reference to the
  database (`ThreadSafeTransaction.cpp:344`), so the shim creates its transactions during the call and
  resets them after each use.
- A callback runs on the simulated process that asked (`sim2.cpp:2581`). If that process was killed, the
  callback never comes (`sim2.cpp:2550`).
- Blocking on a future from the simulator's thread throws (`flow/include/flow/ThreadHelper.h:313`).
- `Unseed` is one random number drawn at the end (`fdbserver.cpp:2432`). It only notices a difference
  that changed how many random numbers were drawn, so the shim also hashes every request and result.
- `fdb_database_reboot_worker` cannot restart a client process: the cluster controller leaves tester
  processes out of the list it uses (`ClusterController.cpp:3524`).
- `Attrition` picks only processes that are not testers (`MachineAttrition.cpp:250`, `:299`). Only `killSelf` hits
  a client: the workload throws `please_reboot` inside it (`MachineAttrition.cpp:291`, `:580`). The test
  then fails (`fdbserver/tester/test.cpp:131`).
- Every test gets random fault workloads on top of its own, unless it sets `runFailureWorkloads = false`
  (`fdbserver/tester/WorkloadUtils.cpp:365`). `sim_test.toml` leaves this on, so whether a seed contains
  faults has to be read from the metrics.

Blood v0.0.22:

- A trap jumps to the innermost `@export` through a thread-local pointer
  (`compiler/llvm/runtime/export_frame.blood:76`). Arena position, allocator caches and export frames are
  thread-local too. This is why fibers need the swap and threads do not.
- A mutex recognises its owner by OS thread (`std/sync/mutex.blood:254`). If a node waits for the store
  while it holds a lock that another node wants, threads hang the simulator and fibers trap.
- Sources of nondeterminism: the library imports `clock_gettime` and `pthread_create`, but not
  `getentropy` or `getrandom`. `std.Map` has an unseeded hash (`std/map.blood:15`). `PoolTasks` starts
  threads. `std.SecureMap`, `std.sys.Random.Live` and `std.sys.Clock.Live` must not be provided.
- Natively `SimClock` is a stub: `fiber_now` returns 0 and `fiber_sleep` does nothing
  (`std/tasks.blood:1862`).

### Not known

- Whether libpg_query can run there. It has its own thread-local state and error handling with `longjmp`.
  On threads both should work unchanged; this was not tried.
- Whether the data is still right after a client was killed: FoundationDB skips the check phase then.
- Memory growth over long runs, and the memory of many nodes (1 MiB of address space per fiber).
- More than one open transaction per node. The shim allows one; the engine needs a pool that is filled
  during `start`.
- Range reads, watches and versionstamps. Only get, set, commit and reset were used.
- Interleaving *inside* a node: `Tasks.Deterministic` runs forks one after the other natively.
- `--emit cdylib` was not tried; the static library was enough.

## Recommendation

1. Build the Milestone 10 bridge as a shared library loaded by the released `fdbserver` through the
   `External` workload with `useCAPI`. Do not build FoundationDB.
2. Use the **`thread`** bridge: one OS thread per simulated SQL node, handed control strictly in turn.
   It needs nothing from Blood beyond its documented embedding functions, and C libraries with
   thread-local state keep working. FoundationDB's documentation warns that extra threads lose
   determinism; that applies to threads that run at the same time, and here only one ever runs.
3. Keep `fiber` as the fallback. It is faster in long runs (item 14) and turns a lock held across a wait
   into a trap, but every Blood upgrade could break its thread-local swap. In every
   comparison made (items 4 and 14) both bridges gave the same run.
4. Do not write the engine as a state machine. It works, but every function that reads the store would
   have to be split at each read, and the simulated code would no longer be the code that ships.
5. Make all FoundationDB calls, `now`, `rnd` and `trace` on the simulator's thread, and compare `Unseed`
   and an event hash over two runs of every seed in CI.
6. Name the fault workloads in the test file and count what reaches Blood. A seed without unknown results
   says nothing about the code that handles them.
7. To test a crashed SQL node, let the shim end one node and start a new one inside a living client.
   `killSelf` shows that the unwinding works, but not that the data survived. This is a proposal; the shim
   cannot do it yet.

## Consequences

- The engine needs no change to run in the simulator, as long as everything outside it comes through
  capabilities.
- `tenax-testkit` needs a `KvStore`, a `Clock` and a random layer over the shim, and must provide no live
  layer. `SimClock` cannot be used natively.
- The bridge should be a package of its own that no program depends on and that links no library
  (item 12). That would be a third package with `ffi`, which the rules did not allow at the time;
  [architecture.md](../../architecture.md#packages) now has it as `tenax-fdb-sim`.
- No lock may be held across a store call if two nodes in one process can share it.
- The bridge tests Tenax over `libfdb_c`. `tenax-fdb-wire` cannot run there, because a workload gets no
  access to the simulator's network; `SimNet` stays its test.
- The transaction workaround stays until FoundationDB fixes `keepAlive`.
- Plan section 4 (D12) says to compile workloads *into* `fdbserver`. Loading them as a library is enough.

## Reproduce

From `prototype/`. Release files come from
`https://github.com/apple/foundationdb/releases/download/8.0.1/`. The header archive lacks
`fdb_c_types.h`, which `fdb_c.h` includes, and `CWorkload.h`; both come from the source tag.

```sh
mkdir -p third_party/fdb/include/foundationdb build/run
release=https://github.com/apple/foundationdb/releases/download/8.0.1
source=https://raw.githubusercontent.com/apple/foundationdb/8.0.1/bindings/c/foundationdb
curl -fL -o third_party/fdb/fdbserver "$release/fdbserver.x86_64"
curl -fL -o third_party/fdb/libfdb_c.so "$release/libfdb_c.x86_64.so"
curl -fL -o third_party/fdb/fdb-headers.tar.gz "$release/fdb-headers-8.0.1.tar.gz"
curl -fL -o third_party/fdb/include/foundationdb/CWorkload.h "$source/CWorkload.h"
curl -fL -o third_party/fdb/include/foundationdb/fdb_c_types.h "$source/fdb_c_types.h"
sha256sum third_party/fdb/fdbserver third_party/fdb/libfdb_c.so third_party/fdb/fdb-headers.tar.gz \
    third_party/fdb/include/foundationdb/*.h
tar -xzf third_party/fdb/fdb-headers.tar.gz -C third_party/fdb/include/foundationdb
chmod +x third_party/fdb/fdbserver
```

| File | SHA-256 |
| --- | --- |
| `fdbserver` | `5ca7388ad5c068bc7477c522fb8e29d22f29f3adc9292c60191d15d368103125` |
| `libfdb_c.so` | `3934e236a33297c8d3a6b7cf3768c96c79df32c7303b459b48fd9183fe85f8fd` |
| `fdb-headers.tar.gz` | `a176e9dde97139f3ddcc14763e09b779a3e9fd21d375e360abcf45ff22c5734a` |
| `CWorkload.h` | `d727ceaa9f334e9a1cc2e643101cf5c5d6ad6d078fd5c4a4a23959b2b438ba6e` |
| `fdb_c_types.h` | `0efd0e813d313df23a730ae10a668e64eb303c1454980c58da5ac9814fb2f11f` |

Build the library:

```sh
mkdir -p build/sim
cp -r kv fdb_ffi build/sim/
sed 's/members: .*/members: ["kv", "fdb_ffi"]/' workspace.blood > build/sim/workspace.blood
sed '/linux: Link/,/^        }/d' fdb_ffi/package.blood > build/sim/fdb_ffi/package.blood
(cd build/sim && blood build fdb_ffi --emit staticlib --emit-header ../tenax_sim.h -o ../libtenax_sim_blood.a)
clang -std=gnu17 -O2 -g -fno-omit-frame-pointer -Wall -Wextra -fPIC -Ibuild -Ithird_party/fdb/include \
    -c fdb_ffi/csrc/sim_shim.c -o build/sim_shim.o
clang -shared build/sim_shim.o build/libtenax_sim_blood.a third_party/fdb/libfdb_c.so -Wl,-z,nodelete \
    -Wl,-rpath,"$PWD/third_party/fdb" -lm -lpthread -ldl -o build/libtenax_sim.so
```

Run a seed twice, each time in an empty directory, and compare the `event_hash` and `Unseed` lines.
`-b on` turns Buggify on. The options in `sim_test.toml` choose the bridge and the deliberate faults.

```sh
mkdir build/run/a build/run/b
(cd build/run/a && ../../../third_party/fdb/fdbserver -r simulation -f ../../../fdb_ffi/sim_test.toml -s 1 -b on)
(cd build/run/b && ../../../third_party/fdb/fdbserver -r simulation -f ../../../fdb_ffi/sim_test.toml -s 1 -b on)
```

The other results use the same command with another file from `fdb_ffi/`:

- Item 10: `sim_client_kill_test.toml`, seed 1. Exit status 1 is expected.
- Item 13: `sim_faults_test.toml`, seeds 1 to 12. The table adds up the `External.*` metrics of all clients.
- Item 14: seed 1, in rounds that take each file once, with GNU `time`. `sim_test.toml` is the standard
  run on `thread`.

```sh
for round in 1 2 3 4 5; do
    for test in sim_cost_thread_empty sim_cost_fiber_empty sim_test sim_cost_fiber_standard \
        sim_cost_thread_large sim_cost_fiber_large; do
        mkdir "build/run/${test}_$round"
        echo "=== $test round $round"
        (cd "build/run/${test}_$round" && /usr/bin/time -f "real=%e user=%U sys=%S switches=%w" \
            ../../../third_party/fdb/fdbserver -r simulation -f "../../../fdb_ffi/$test.toml" -s 1 -b on)
    done
done
```

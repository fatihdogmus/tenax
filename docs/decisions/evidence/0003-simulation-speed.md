# 0003. Simulation speed in the Blood interpreter

> Evidence behind [ADR-0003](../0003-simulation-speed.md), as written at the time. Numbers such as D12 are explained in
> [the table of old numbers](../README.md#the-old-numbers-d1-to-d18).

Status: accepted (prototype finding)

The code is in the Git history at commit `2c4d284`, in `prototype/`.

## Context

In Blood 0.0.22, `Tasks.Deterministic` interleaves tasks only in the interpreter (D12, [testing.md](../../testing.md)). So
multi-node simulation tests run interpreted, and their seed budgets depend on its speed. This is
question 3 of Milestone P: how many simulated transactions per second does the interpreter manage
with 3 SQL nodes and a minimal `SimKvStore`?

**Answer.** About **1,000 simulated transactions per second on one CPU core**, about 1 ms each, in
one process. One test case (one seed) can hold only a few thousand of these transactions before
the interpreter hits its 64 MiB heap cap, and then the test does not run: 2,400 fit, 2,600 do not.

- About 1,000 per second: this engine, with the history hash (0.98 ms each).
- About 1,100 per second: the same without the history hash.
- About 1,350 per second: no engine and no hash, only the store, the scheduler and the harness. An
  engine cannot make this store faster than that.
- A figure for a real Tenax SQL layer was not measured. It does more per transaction.
- Several `blood test` processes add up: 16 of them reach about 12,000 per second on 32 CPUs.

## Evidence

### Measured

Test machine: Linux x86-64, 32 CPUs, shared with other work. Blood 0.0.22.

**Code states.** A number with no mark is from the code in this change.

- **†** older code: before the history switch and the direct store variant were added.
- **‡** older still: before the test harness was also rearranged.

The engine, the store's behaviour and the workload are the same in all three. The counters of the
3 node, w 8 run at 1,000 transactions are the same in † and in the code in this change.

**What was run.** 3 node tasks (1 and 5 for comparison) call `engine.execute` over one shared
`SimKvStore`. Statements are `engine.ast` values. There is no parser, because the parser is C code.

- One **simulated transaction** is one statement, attempted once and never retried. It is one
  `KvStore` transaction: `begin`, `get` the table definition, `get` the row, `set` (only an
  `INSERT` of a free key), then `commit` (`rollback` for a duplicate key).
- A node's i-th statement picks a key in `i..i + w`, and is an `INSERT` or a `SELECT` with equal
  chance. A smaller width `w` is more contended.
- Every store operation sleeps a seeded 1 to 1,000 µs of virtual time, so it is a task switch
  point. The store keeps versions per key and checks read conflicts at commit. It also hashes
  every operation, its virtual time, keys, values and outcome into a history hash.
- The table creation and an in-memory invariant check run in every test case. They are in the
  time but not in the transaction count. No final read-back of the rows is done when measuring.

**One run of 1,000 transactions, seed 1** (the same for every repetition):

| Point | Committed | 40001 | 23505 | Store operations | Transactions another one interrupted | Operations that switched transaction | Value bytes read | Key+value bytes written |
|---|---|---|---|---|---|---|---|---|
| 1 node, w 8 † | 910 | 0 | 90 | 4,384 | 0 | 1,000 | 18,437 | 10,633 |
| 3 nodes, w 8 | 781 | 16 | 203 | 4,267 | 997 | 3,582 | 22,564 | 7,228 |
| 5 nodes, w 8 † | 701 | 33 | 266 | 4,215 | 993 | 3,849 | 24,817 | 5,666 |
| 3 nodes, w 1 † | 817 | 41 | 142 | 4,328 | 998 | 3,642 | 20,583 | 8,857 |
| 3 nodes, w 1000 † | 916 | 1 | 83 | 4,387 | 992 | 3,700 | 18,246 | 10,805 |

**Time of one test case** in the interpreter (`--engine vm`), in milliseconds as reported by
`--slowest`. Median (min to max) of 5 repetitions, each started alone, with cached verdicts off.
Load average was between 12 and 15.

| Point | 100 transactions | 1,000 | 2,000 | 10,000 † |
|---|---|---|---|---|
| 1 node, w 8 | 453 (398–510) | 1,433 (1,218–1,452) | 2,307 (2,155–2,969) | does not run |
| 3 nodes, w 8 | 401 (364–441) | 1,286 (1,223–1,402) | 2,470 (2,237–2,679) | does not run |
| 5 nodes, w 8 | 417 (383–437) | 1,294 (1,159–1,691) | 2,343 (2,256–2,557) | does not run |
| 3 nodes, w 1 | 400 (364–466) | 1,268 (1,149–1,421) | 2,266 (2,115–2,435) | does not run |
| 3 nodes, w 1000 | 380 (361–469) | 1,312 (1,202–1,473) | 2,397 (2,258–2,703) | does not run |

- Each extra transaction costs about **1.0 ms**. Each test (not each seed) has a fixed cost of
  about **0.3 s**. Node count and contention change little.
- The five points run one after another in one command. The whole `blood test` command took
  2.92 s (2.75–3.50) at 100, 7.59 s (6.91–8.35) at 1,000 and 12.93 s (11.94–16.18) at 2,000.
- The part outside the tests, compile and start-up with a warm store, was 0.85 s (median of those
  15 commands, 0.72 to 3.18). It was about 2 s ‡ with a store that had seen more edits.
- A first run of the whole suite from an empty store took 12.3 s †.

**Where the time goes.** 3 nodes, w 8, four variants. "No engine" makes the same `begin`, `get`,
`get`, `set`, `commit` and `rollback` calls with the same bytes directly; a test checks that it
leaves the same history hash and counters as the engine. "No hash" turns off
`Options.hash_history`. Times are one test of 10 seeds of 1,000 transactions, median (min to max)
of 5, load average 7 to 14. Steps are interpreter instructions for one case of 1,000
transactions; they are exact and do not vary with load (one run).

| Variant | Test time, ms | Per transaction | Per second | Steps |
|---|---|---|---|---|
| Engine, hash | 9,846 (9,514–12,447) | 0.98 ms | 1,000 | 9,383,130 |
| Engine, no hash | 9,175 (9,000–9,984) | 0.92 ms | 1,100 | 7,870,608 |
| No engine, hash | 8,033 (7,588–8,285) | 0.80 ms | 1,250 | 7,893,576 |
| No engine, no hash | 7,401 (6,732–9,913) | 0.74 ms | 1,350 | 6,381,044 |

- The **history hash** is about **7% of the time** and 16% of the instructions.
- The **engine** (with building the statement values) is about **18% of the time** and 16% of the
  instructions.
- The store, the scheduler and the harness are the other three quarters of the time.
- A step does not take a fixed time, so the two shares differ.
- One of the five repetitions had "no engine, no hash" slower than "no engine, hash" (9,913
  against 8,285 ms). Hashing cannot cause that; it is noise on a shared machine.

**A cheaper way to detect a different history**, as strong for the determinism check: hash only
where histories are compared. The determinism test keeps `hash_history` on and is unchanged;
ordinary seeds can turn it off and save the 7%. The measurement points above still have it on.

To make the comparing runs themselves cheaper, there are two candidates, neither one built or
measured:

- Keep the event bytes and compare them. No collision can hide a difference, but the log uses heap.
- `std.hash.crc32`. The interpreter computes CRC-32 itself, not as interpreted code, but the
  standard library asks it to only for inputs of 32 bytes or more. The keys and values here are
  shorter, so they would have to be collected first. 32 bits is also weaker than the 64-bit hash.

**Heap per transaction.** The interpreter's heap counter cannot be read from a test, so this comes
from how many transactions fit under the 67,108,864 byte cap. The figures are averages over a
case, setup included.

| Variant, 3 nodes, w 8 | Fits | Does not fit | Bytes per transaction |
|---|---|---|---|
| Engine, hash | 2,400 | 2,600 | 25,800 to 28,000 |
| Engine, no hash | 2,600 | 2,800 | 24,000 to 25,800 |
| No engine, hash | 3,200 | 3,400 | 19,700 to 21,000 |
| No engine, no hash | 3,400 | 3,600 | 18,600 to 19,700 |

The engine builds about 6 kB per transaction, and the store, the scheduler and the harness the other
19 to 20 kB. The hash's share is at most about 4 kB; the steps of 200 transactions are too coarse to
say more.

**Several processes at once.** Each process is one `blood --frozen test` command with its own 20 seeds
of 1,000 transactions, 3 nodes, w 8. Median (min to max) of 3 rounds. The load average was 5 before
the first round and 46 after the last.

| Processes | Total transactions per second | Wall time of all, s | Test time per process, s |
|---|---|---|---|
| 1 | 1,040 (958–1,049) | 19.2 (19.1–20.9) | 17.6–19.2 |
| 2 | 2,060 (1,971–2,062) | 19.4 (19.4–20.3) | 17.2–18.5 |
| 4 | 3,920 (3,742–3,947) | 20.4 (20.3–21.4) | 17.8–19.1 |
| 8 | 7,330 (6,717–7,370) | 21.8 (21.7–23.8) | 17.1–20.1 |
| 16 | 12,230 (11,958–12,549) | 26.2 (25.5–26.8) | 18.2–20.2 |

- The tests themselves hardly slow down. What grows is the part around them, start-up and exit, from
  about 1.5 s for 1 process to about 6 s for 16.
- The processes shared one `.blood` store without an error. All used `--frozen`. Without it, a
  `blood check` that ran next to a `blood test` once made the test refuse to run (`superseded`).
- Each process had a peak resident size of 1.1 GB. That is more than under "Limits" below, where the
  workspace did not yet have the packages for FoundationDB, the parser and the server.

**Many seeds in one test** (3 nodes, w 8) ‡:

| Command option | Transactions | Test time | CPU used by the command |
|---|---|---|---|
| `--seeds 1000001:32` | 32 × 1 | 0.46 s | 202% (compile included) |
| `--seeds 100000001:32` | 32 × 100 | 3.56 s | 135% |
| `--seeds 1000000001:40` | 40 × 1,000 | 41.4 s | 102% |

- Seeds run **one after another on one CPU** ‡. Total throughput of one command with many seeds
  was 900 to 970 transactions per second ‡.
- A seed costs about 5 ms beyond its transactions (from the 32 × 1 run) ‡.
- The 41 s run passed, so the default 30 s timeout is not per test ‡.

**Limits.**

- **Heap cap.** All five points run at 2,000 transactions. At 2,500 †, the 3 and 5 node points at
  w 8 run and the other three do not. At 3,000 † none run. The result is
  `gap ... VM byte cap spent (67108864)`, the test is counted as `refused`, and the exit status
  is 2. It is not reported as a pass. The cap counts everything built during the case, not only
  what is still live. This standalone test (not part of the prototype) keeps almost nothing,
  passes natively, and is refused by `blood test --engine vm`:

  ```blood
  test "short-lived vectors add up against the VM byte cap" {
      let total: u64 = 0
      for i in 0..200000 {
          let scratch: Vec<u64> = Vec.filled(100, i)
          total += scratch.len()
      }
      assert total == 20000000
  }
  ```

- **Memory.** Peak resident size of the whole command, compiler included: about 0.35 GB at 100
  transactions, 0.48 to 0.53 GB at 1,000 and 0.64 GB at 2,000. It did not add up across seeds
  (0.67 GB ‡ for 40 × 1,000). It was higher with a store that had seen more edits (up to
  0.9 GB ‡).

**Without interleaving**, for reference †. The nodes run one after another, which is what inline
forks do. Same statements and store, 3 nodes, w 8, median (min to max) of 5:

| Run | Transactions | Test time | Per transaction |
|---|---|---|---|
| Interpreter, inline † | 2,000 | 2,252 ms (2,113–2,697) | about 1.0 ms |
| Native `--release`, inline † | 100,000 | 155 ms (133–168) | about 1.6 µs |
| Native `--dev`, inline † | 100,000 | 842 ms (811–851) | about 8.4 µs |

- The interpreter is about **600 times** slower than `--release` † and 120 times slower than
  `--dev` †. The sizes differ, because 2,000 native transactions are too quick to time and
  100,000 do not run interpreted.
- Interleaving itself costs about 10%. In five runs of each, one after another, 2,000 transactions took
  1,941 ms (1,895–2,446) inline and 2,135 ms (2,090–2,223) interleaved.
- Blood does not allow the interleaved test to run natively ("use --engine vm").

**The simulation is real.** Tests in `sim/simulation_tests.blood` assert that tasks switch inside
transactions, that 1020 conflicts happen, that one seed gives the same counters and history hash
twice and different seeds give different hashes, and that a store with the conflict check turned
off breaks the invariant "one successful `INSERT` per key, and reads return it".

### Read in source

All paths are in the Blood repository at tag `v0.0.22`.

- `std/tasks.blood:1879-1892`: the `Tasks.Deterministic` layer. `std/tasks.blood:1788`: natively,
  `fiber_spawn` just runs the job.
- `compiler/eval/vm_fibers.blood:1647-1659`: the interpreter picks a ready task by the seed, and
  moves the virtual clock to the next sleeper when none is ready.
- `compiler/eval/api.blood:42-54`: the interpreter's heap frees nothing; `VM_MAX_BYTES` is
  67,108,864 and is the default byte budget.
- `compiler/runner/selected_test_exec.blood:1369`: the test runner sets the step and allocation
  budgets and leaves the byte budget at its default. `blood test -h` lists no option for it.
- `compiler/runner/test_exec.blood:1342` and `:1362`: per case, at most 200,000,000 steps and
  1,000,000 allocations. Neither was reached here; the byte cap came first.
- `compiler/runner/selected_test_exec.blood:1218` and `:1235`: one deadline per case, and cases
  run in one serial loop. `compiler/runner/test_exec.blood:7`: the default deadline is 30 s.
- `compiler/runner/sim.blood:180`: a test with fiber operations is refused natively.
- `compiler/drive/test_run/exec/entry.blood:18`: `--engine vm` cannot show output.
- `compiler/eval/interp_tests.blood:1739`: `std.perf.heap_bytes()` is a gap in the interpreter.
- `std/hash_fast.blood:17` and `:470`: `fnv1a_from` and `wyhash` are ordinary Blood code.
- `std/hash_fast.blood:70-77`: `std.hash.crc32_from` uses the CRC intrinsic only for 32 bytes or
  more. `compiler/eval/interp_simd.blood:685`: the interpreter's own code for that instruction.

### Not known

- The cost per transaction of a real SQL layer.
- Where the time inside the store, scheduler and harness goes. Only the engine and the hash were
  separated.
- Throughput with more than 16 processes, or on fewer CPUs than processes.
- The cost with range scans, larger rows, more columns, a real planner, a wire protocol, a network
  simulation, fault injection, `std.Tape` draws or a strict-serializability checker. None were in
  the workload.
- The speed on another machine or with no other load.

## Recommendation

Size seed budgets with this, where the seeds are split evenly over `processes` `blood test`
commands that run at the same time:

```text
seconds ≈ (start + 0.3 × tests + seeds / processes × (0.005 + 0.001 × transactions_per_seed))
          × slowdown(processes)
```

- `start` is compile and start-up: about 1 s with a warm store.
- `0.005` is the cost of one more seed ‡.
- `slowdown(processes)` is the wall time of that many identical commands run together, divided by the
  wall time of one alone: 1.01 for 2, 1.06 for 4, 1.14 for 8 and 1.36 for 16 on 32 CPUs, for commands
  that take 20 s. Most of it is start-up, so longer commands slow down less.
- Each process needs about 1.1 GB of memory.

The last term is summed over the tests. It holds only for transactions like the ones above, up to
2,000 per seed.

| Transactions per seed | Seconds per seed | Seeds per CPU minute, one process |
|---|---|---|
| 100 | 0.11 | about 560 |
| 300 | 0.31 | about 195 |
| 1,000 | 1.0 | about 60 |
| 2,000 | 2.0 | about 30 |
| 2,600 and more | does not run | 0 |

Not included: parser, wire protocol, a real planner, network simulation, faults and a history
checker. A real Tenax transaction will cost more and allocate more, so treat 1,000 per second as
an upper bound and measure again when Milestone 2 has its simulation.

- Prefer many short seeds to a few long ones. Keep a case at or below 1,000 transactions of this
  size, to leave room under the heap cap.
- Make CI fail on a `gap` (exit status 2). A case over the cap tests nothing.

## Consequences

- A long simulated history does not fit in one test case. Checks such as strict serializability
  have to work on histories of at most a few thousand simple transactions.
- Inference, not tested: a simulation test cannot build a transaction near FDB's 10 MB write
  limit cheaply, because bytes built count against 64 MiB. The limit checks may need smaller
  injected limits in `SimKvStore`.
- D12 holds: keep simulated workloads small. It should also name the per-case heap cap.
- A test cannot print from the interpreter (`dbg` is refused). The measurement tests report their
  counts by failing on purpose. Without `--frozen`, `blood test` keeps that failing seed and runs
  it again on the next plain run.

## Reproduce

In `prototype/`. `BLOOD_NO_VERDICT_CACHE=1` makes every run execute again. A test's seed encodes
`transactions × 1,000,000 + seed`.

```sh
blood check
blood lint
blood test

# Time of one case, all five points: 100, 1,000, 2,000, and 10,000 (refused).
BLOOD_NO_VERDICT_CACHE=1 blood test --tag bench --engine vm --seed 100000001 --slowest 10
BLOOD_NO_VERDICT_CACHE=1 blood test --tag bench --engine vm --seed 1000000001 --slowest 10
BLOOD_NO_VERDICT_CACHE=1 blood test --tag bench --engine vm --seed 2000000001 --slowest 10
BLOOD_NO_VERDICT_CACHE=1 blood test --tag bench --engine vm --seed 10000000001 --slowest 10

# Engine and history hash, on and off: time, then steps (fails on purpose).
BLOOD_NO_VERDICT_CACHE=1 blood test --tag profile --engine vm --seeds 1000000001:10 --slowest 10
blood --frozen test --tag profile --engine vm --seed 1001000000001

# Heap per transaction: 2,200 to 3,600 transactions, until every variant stops fitting.
for size in 2200 2400 2600 2800 3000 3200 3400 3600; do BLOOD_NO_VERDICT_CACHE=1 blood test --tag profile --engine vm --seed "${size}000001"; done

# Several processes. Change `{1..4}` for the number of processes. Run `blood test` once first,
# because `--frozen` does not read edits.
/usr/bin/time -f "total wall=%es" bash -c 'for process in {1..4}; do (BLOOD_NO_VERDICT_CACHE=1 /usr/bin/time -f "process $process wall=%es cpu=%P maxrss=%MkB" blood --frozen test -k "bench n3 w8" --engine vm --seeds "$((1000000001 + process * 100)):20" --slowest 1) & done; wait'

# Many seeds.
BLOOD_NO_VERDICT_CACHE=1 blood test -k "bench n3 w8" --engine vm --seeds 1000001:32 --slowest 3
BLOOD_NO_VERDICT_CACHE=1 blood test -k "bench n3 w8" --engine vm --seeds 100000001:32 --slowest 3
BLOOD_NO_VERDICT_CACHE=1 blood test -k "bench n3 w8" --engine vm --seeds 1000000001:40 --slowest 3

# Without interleaving.
BLOOD_NO_VERDICT_CACHE=1 blood test -k "inline vm n3 w8" --engine vm --seed 2000000001 --slowest 3
BLOOD_NO_VERDICT_CACHE=1 blood test -k "inline native n3 w8" --engine native --release --seed 100000000001 --slowest 3
BLOOD_NO_VERDICT_CACHE=1 blood test -k "inline native n3 w8" --engine native --dev --seed 100000000001 --slowest 3

# Counts of the 1,000 runs (fails on purpose).
blood --frozen test --tag bench --engine vm --seed 1001000000001
```

Peak memory: put `/usr/bin/time -v` before a command.

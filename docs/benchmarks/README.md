# Tenax benchmarks

Each benchmark has a folder of its own. We run them again and again, so that a trend shows and not a single number.

| Benchmark | What it asks | Results |
|---|---|---|
| [keys](keys/README.md) | How fast are rows read by their key? | [trend](keys/trend.md), [PostgreSQL](keys/postgres.md) |
| [lists](lists/README.md) | How fast is `IN` with 10 to 100,000 items? | [trend](lists/trend.md), [PostgreSQL](lists/postgres.md) |
| [filters](filters/README.md) | How fast are filters and sorts that no key helps? | [trend](filters/trend.md), [PostgreSQL](filters/postgres.md) |
| [writes](writes/README.md) | How fast are inserts and deletes? | [trend](writes/trend.md), [PostgreSQL](writes/postgres.md) |
| [clients](clients/README.md) | How much do 1, 8 and 32 clients get done at once? | [trend](clients/trend.md), [PostgreSQL](clients/postgres.md) |

**[Tenax beside CockroachDB, YugabyteDB and PostgreSQL](others/README.md)** has the numbers that we want to beat. `testkit bench-cluster` measures clusters of all of them, as that page describes. The rest of this page is about `testkit bench`, which measures one server.

In each of the other folders:

| File | What it holds | Who writes it |
|---|---|---|
| `README.md` | What is measured, and how it is run against Tenax and PostgreSQL | We do |
| `postgres.md` | The one reference of PostgreSQL that every run is compared with | `testkit bench` |
| `trend.md` | All runs under each other, below the reference | `testkit bench` |
| `runs/DATE-COMMIT.md` | One run: its results, how it was run, and **what to improve next** | `testkit bench`, and we write the part about improvements |

The `.json` files hold every single time that was measured. The pages are made from them.

The [benchmarks that are still to come](#3-workloads) are those that CockroachDB and YugabyteDB publish. The [plan](../plan/README.md) says when each one runs.

## Run the benchmarks

You need Linux on x86-64, 8 GB of free memory and about 5 GB of free disk. Run everything from the root of the repository.

**Once for each checkout:** do steps 1 to 4 of [Set up](../../testkit/README.md#set-up). They install the tools and download libraries with pinned versions and checksums. Then build the image with PostgreSQL 18.6:

```sh
docker compose build oracle
```

**For each run:**

1. Take the newest `main`, without changes of your own. `git status --short` must print nothing.

   ```sh
   git switch main
   git pull --ff-only
   ```

2. Build both programs. Build `testkit` without `--dev` here, or the client is slower than what it measures.

   ```sh
   blood build tenax.main --symbols -o testkit/out/tenax
   blood build testkit.main -o testkit/out/testkit-bench
   ```

   `--symbols` keeps the names of Tenax's functions, which the sections **Functions** and **Memory** of a page show.

3. Stop other work on the machine: builds, tests, other containers. The runner refuses to start if the load of the last minute is above a quarter of the processors, which is 8 of 32. `uptime` shows it.
4. Run all benchmarks, or one of them with `--only keys`:

   ```sh
   testkit/out/testkit-bench bench --tenax testkit/out/tenax
   ```

5. Open each new page in `runs/`. Write under "What to improve next" why the slow lines are slow, how you found out, and what to change. Look at the line of the run before: did the last improvement work?
6. Commit the folder `docs/benchmarks`.

**To measure another commit,** such as an older one or a branch, build only `tenax` there, in a worktree with the libraries of [Set up](../../testkit/README.md#set-up). Then run step 4 in the first checkout with `--tenax /path/of/the/worktree/testkit/out/tenax`. The runner takes the commit from the checkout that holds the program, so the program must be built from that commit.

**What the runner does,** the same way each time:

* It starts one FoundationDB process (`memory` engine, one copy), one Tenax server and one PostgreSQL 18.6 container, all empty, on this machine. Tenax and PostgreSQL have their default settings, so PostgreSQL waits for the disk at each commit (`fsync` on). At the end it removes all three.
* FoundationDB gets 4 GiB for data, far more than the benchmarks need. It slows down all writers when less than 100 MB is free, so a small store would measure that and not Tenax.
* It loads the same 100,000 rows into both, and runs `VACUUM ANALYZE` on PostgreSQL. Row number `n` always holds the same values, so nothing is random except which rows many clients read.
* **It compares every answer first.** `testkit` runs each statement once on both. If Tenax and PostgreSQL disagree about any row, the run fails and nothing is saved. After the writes, it compares the rows that both hold.
* **Then `pgbench` measures.** It takes three rounds. In each round every statement runs up to 10 times on Tenax and then on PostgreSQL, over one connection to `127.0.0.1`. A statement for which this takes longer than 3 seconds runs fewer times, but at least once a round.
* A time runs from sending the statement until the last row has arrived. The greatest time often shows the start of a new connection. Read the median.

**To try something out** while you work, add `--draft`. It also runs on a busy machine and with uncommitted changes, and takes other sizes such as `--rows 10000 --rounds 1`. It saves nothing, because nobody could repeat it.

**The reference of PostgreSQL** is set by the first run and then stays, so that all runs are compared with the same values. Each run still measures PostgreSQL. If "PostgreSQL in this run" is far from the reference, the machine was slower or faster that day, and Tenax's times changed for the same reason. Set a new reference with `--new-reference` only after moving to another machine, another PostgreSQL version, or other statements, and say so in the commit. Times from two tools cannot be compared, so the trend shows only the runs that were measured by the same tool as the reference.

**How to read the page of a run:**

* **Statement phases** shows, for each kind of statement, how long one exchange spends in each phase of the server on average, and the p50, p95 and p99 of the total.
* **Load** shows how many processors were busy on average while Tenax was measured: the whole machine, the Tenax server, the FoundationDB process and everything else, mostly `pgbench`, with the disk and network rates. Tenax close to the number of processors means the machine is full. FoundationDB close to 1 means the store is the bottleneck, because one `fdbserver` process uses one processor at most. Short statements are measured for a fraction of a second, while Linux counts processor time in steps of 10 ms, so small values are rough.
* **Functions** shows which functions of the Tenax server used the processor, from samples that `perf` took in a pass of its own after the timed rounds, so it does not change the times. It counts time on the processor and not time spent waiting. "Called from" may skip a function in between when a small one is at the top. It needs `perf` and a `kernel.perf_event_paranoid` of 2 or less; without them, the page says that it was not measured. FoundationDB's client library and the C library have no names here, so their share stands as `unknown in libfdb_c` and `unknown in libc`, and functions of the SQL parser have no caller. The pages of `testkit bench-cluster` [take their samples differently](others/README.md).
* **Memory** shows what the Tenax server allocates for one run of each statement, and the five functions that ask for the most. It counts everything that is asked for during the statement, also what is given back at once, so it is not the size of the server. It is measured on servers of their own, apart from the timed rounds, so it does not change the times. The names of the functions need `nm`; without it, the page shows functions of the standard library instead of those that called them.

**What these numbers do not show:** All programs share one machine, so there is no network between them, and FoundationDB keeps one copy. A real cluster is slower for a single statement and can serve more clients.

Records: [published benchmarks](../choices.md#published-benchmarks) on which benchmarks, [one development machine](../choices.md#one-development-machine) on where they run.

## 1. Rules

1. **Correct first.** A run counts only if its consistency checks pass afterwards. A fast run that loses or duplicates data is a failed run.
2. **The target is to beat CockroachDB and YugabyteDB** on the same machine ([why these two](../choices.md#the-databases-to-beat), [results](others/README.md)). PostgreSQL shows how fast one server can be. The numbers that others publish are only a reference. The owner sets targets in numbers after Milestone 7, from measured data.
3. **No special cases.** Never detect a benchmark's tables or queries in engine code. Anything tuned for a run must be a documented setting any user can change.
4. **Compare like with like.** Only put two results side by side if machine type, machine count, copies of the data, data size and client settings match, or the differences are listed next to the numbers. Count FoundationDB's machines as part of Tenax's cluster: the other systems store data on the same machines that run SQL.
5. **Publish everything needed to repeat a run:** versions, machine types, configuration, FoundationDB's [storage engine](../choices.md#rocksdb-for-fault-tests-and-benchmarks), exact commands, raw output, and runs that went badly.
6. **Always report the retry rate.** Tenax answers contention with `40001` where others wait on locks. Report successful transactions per second, latency at p50, p95 and p99 **including retries**, the `40001` rate and the rate of other errors.
7. **Name TPC workloads honestly.** Ours are "derived from TPC-C" and "derived from TPC-H", unaudited, and not comparable to published TPC results.
8. **Run every database at `SERIALIZABLE`.** Ask each server for its level through the same connection the tool uses, and fail the database if it is another level. Tenax is strictly serializable.

## 2. Where runs happen

| Place | Used for | Numbers may be used for |
|---|---|---|
| GitHub-hosted CI | Tiny data sizes, to show the benchmarks still work. Measures the previous and the new commit in the same job, because hosted machines vary too much to compare across jobs. | Catching large regressions |
| Development machine | Every benchmark, before milestone gates | Tracking Tenax over time, and comparing it with other databases run on the same machine |
| Rented cloud machines | Optional. Runs that match the published setups | Comparing with the vendors' published numbers |

**Everything required for v1.0 runs on the development machine,** except the [first full comparison of clusters](../plan/milestone-5.7.md#after-this-part). This is a solo project without a hardware budget, so no milestone gate may need rented machines. If the owner ever wants a rented run, they approve its expected cost first.

**The machine** (December 2026): a virtual machine with 32 CPUs, 60 GB of memory and no swap, and one 250 GB virtual disk with 66 GB free. Other work was using about 30 GB of the memory.

| Setup | Database nodes | Load generator |
|---|---|---|
| Normal and TPC-C derived | 3 × 8 CPU, 8 GB | The remaining 8 CPU |
| Faults | 6 × 4 CPU, 4 GB | The remaining 8 CPU |

* Run nodes as containers, and cap each one's CPU, memory **and disk I/O**. Without a disk cap, all nodes compete for the one disk and adding a node shows nothing. These sizes are starting points; confirm that FoundationDB is stable at them in Milestone 4.
* Stop other work on the machine during a run. Repeat each run at least three times and report the spread, because other virtual machines on the same host can affect it.
* Run vanilla PostgreSQL 18, CockroachDB and YugabyteDB on the same machine, one at a time, with the same tools, limits and number of data copies (PostgreSQL has one node; say so). `pgbench` measures the time for all of them. Each one waits for the disk at every commit; if that is not its default, say so. This is the comparison that counts.
* Say in every report that all nodes shared one machine and one disk. Such runs do not show real network cost, behaviour at large scale, or survival of hardware failure.

FoundationDB's `triple` mode keeps three copies, like the published results, but needs at least four machines to survive losing one, and is recommended for five or more. Use `triple` on three machines only for throughput comparisons, and say that it is not fault tolerant there. Fault runs use at least five, which may be containers.

## 3. Workloads

| Workload | Why | Tool | Works from |
|---|---|---|---|
| **KV** (0%, 50% and 95% reads) | Cost of a single-row read or write, and scaling as machines are added. CockroachDB uses KV 95 for its scaling results; YugabyteDB publishes single-row inserts and selects. | `pgbench` with custom scripts and `--max-tries` | Milestone 4 |
| **YCSB** (A, B, C, E, F) | Standard mixes of reads, updates, inserts and short scans, with skewed keys | BenchBase | Milestone 4 |
| **sysbench OLTP** (`point_select`, `read_only`, `read_write`, `write_only`, `insert`, `update_index`, `update_non_index`, `delete`) | Shows which kind of statement is slow. Both vendors run it. | `sysbench` | Milestone 5 |
| **TPC-C derived** | The main result: realistic orders and payments, with contention. Both vendors lead with it. | BenchBase | Milestone 5 |
| **Scan and write** | One transaction in five reads a fifth of a table and writes one result, while the others update that table. This is the worst case for a database that never waits | `pgbench` with custom scripts and `--max-tries` | Milestone 5 |
| **TPC-B-like** | PostgreSQL's own default benchmark; very high contention | `pgbench` | Milestone 5 |
| **Performance under faults** (Section 5) | Speed while things break | TPC-C derived workload plus the Milestone 4 chaos harness | Milestone 7, complete in Milestone 14 |
| **TPC-H derived** | Join planning | BenchBase | Milestone 13 |

Notes:

* **TPC-C:** For headline results use the specification's keying and thinking times (BenchBase's `preExecutionWait` and `postExecutionWait`, commented out in its sample file). They cap throughput at 12.86 tpmC per warehouse, and **efficiency** is the share of that cap achieved. The result is the largest number of warehouses that stays at or above 85% efficiency. Runs without waits are contention stress tests; label them so.
* **TPC-C size on the development machine:** A warehouse takes roughly 80 MB per copy, so start with 100 warehouses (about 24 GB with three copies). With waits, 100 warehouses cap at 1,286 tpmC, which shows efficiency and latency but probably not the machine's limit. Use the runs without waits to compare maximum throughput between databases.
* **TPC-C tables:** They have the foreign keys of the specification, on every database that is compared.
* **TPC-C checks:** `tenax-testkit` runs the specification's consistency conditions as SQL after loading and after every round. BenchBase does not do this itself.
* **YCSB:** BenchBase sets the mix with weights. Workload D is left out because it reads the newest rows most often, which BenchBase cannot do.
* **Scan and write:** Report the share of scanning transactions that commit, for Tenax and for PostgreSQL, both at `SERIALIZABLE`. The mix follows [Wang and others](https://arxiv.org/pdf/1605.04292), section 8.4. There, a database that checks reads only at commit, like FoundationDB, fell below 20% of the throughput of snapshot isolation at 60 threads. That one ran in memory and kept a single version of each row, so its number is a warning and not a prediction.
* **sysbench** already treats `40001` as retryable; include its ignored-error count in the retry rate. It creates its secondary index after loading. Until online index builds exist (Milestone 8), create the index first or keep tables small.
* **TPC-H:** Queries longer than five seconds must [renew their snapshot](../transactions.md#renewing-the-snapshot), and fail if their data changes. Use it to compare Tenax plans with each other, and do not publish it as a comparison with analytical databases.
* **Not adopted:** TPC-E, TPC-DS and vector benchmarks. They test things v1.0 does not aim at.

### Tools and licences

| Tool | Licence | Use |
|---|---|---|
| [BenchBase](https://github.com/cmu-db/benchbase) | Apache-2.0 | Run unmodified. Its latest tagged release is old, so a commit is pinned. It already retries `40001`. YCSB keeps the type `NOISEPAGE` on every database, so that its results stay comparable with the earlier runs. TPC-C uses the tables of `POSTGRES`, which have the foreign keys, on every database. |
| `pgbench` | PostgreSQL | From the pinned PostgreSQL 18 |
| [sysbench](https://github.com/akopytov/sysbench) | GPL-2.0 | Run as a separate program. Never copy its code or scripts into this repository. |

**CockroachDB's benchmark code** may be used from `v23.2.15` only ([CockroachDB's code](../choices.md#code-from-cockroachdb)). `pkg/workload/tpch` contains code from the TPC's own generator and must not be copied. Newer versions may be run and measured, but not read, under [the conditions of their licence](../choices.md#the-databases-to-beat).

Pins go in `docs/VERSIONS.md`. `tenax-testkit` holds the configuration files and the runner that starts a cluster, loads data, runs the workload, checks consistency and writes one result file per run.

## 4. Published numbers for reference

Collected from the vendors' documentation in December 2026. Recheck before quoting them publicly.

**TPC-C derived**

| System | Cluster | Warehouses | tpmC | Efficiency |
|---|---|---|---|---|
| YugabyteDB | 3 × 2 vCPU | 500 | 6,416 | 99.78% |
| YugabyteDB | 3 × 4 vCPU | 1,000 | 12,830 | 99.77% |
| YugabyteDB | 3 × 8 vCPU | 2,000 | 25,646 | 99.71% |
| YugabyteDB | 3 × 16 vCPU | 4,000 | 51,344 | 99.81% |
| CockroachDB | 3 × `c5d.4xlarge` (16 vCPU) | 2,500 | 31,065 (sample output) | 96.6% |
| CockroachDB | 15 × `c5d.4xlarge` | 13,000 | not collected | not collected |
| CockroachDB 21.1 | 81 × `c5d.9xlarge` (36 vCPU) | 140,000 | 1,684,437 | 95.45% |

For scale-out, YugabyteDB reports 25,646, 34,213, 42,773 and 51,297 tpmC on 3, 4, 5 and 6 nodes of 8 vCPU. The warehouse column of that table does not fit its own throughput; the commands on the same page use 2,000 warehouses for 3 nodes and 2,666 for 4.

**YCSB, YugabyteDB**, 3 × `c5.4xlarge` (16 vCPU), 1 million rows

| A | B | C | D | E | F |
|---|---|---|---|---|---|
| 37,377 ops/s | 66,875 | 77,068 | 63,676 | 63,686 | 29,500 |

**sysbench, YugabyteDB**, 3 × `c5.2xlarge` (8 vCPU), three copies, TLS on, 10 tables of 100,000 rows

| Workload | Transactions/s | Average latency | Statements per transaction |
|---|---|---|---|
| `oltp_read_only` | 4,616 | 13 ms | 10 point selects |
| `oltp_read_write` | 245 | 98 ms | 10 point selects, 10 index updates, 10 non-index updates, 1 insert, 1 delete |
| `oltp_update_index` | 260 | 92 ms | 10 index updates |

These are not sysbench's defaults, and YugabyteDB uses its own fork. Match the statement counts before comparing.

**KV, YugabyteDB**, 100 × `c5.4xlarge`: 1.26 million single-row inserts per second, and 2.8 million single-row selects per second. CockroachDB states about 1 ms for a single-row read and 2 ms for a single-row write within one availability zone.

## 5. Performance under faults

Modelled on CockroachDB's "Performance under Adversity": one TPC-C derived workload keeps running while faults get steadily worse, and the measurement never stops. CockroachDB publishes its configurations but says they cannot be run as they are outside its own tooling, so this is our own implementation on the Milestone 4 chaos harness.

| Phase | CockroachDB | Tenax |
|---|---|---|
| 1. Baseline | Steady load | Same |
| 2. Internal work | Change data capture, full backup, schema changes, rolling upgrade | Online index build (Milestone 8), backup, and a rolling upgrade of SQL nodes and of FoundationDB to a patch release (Milestone 14). Change data capture is after v1.0. |
| 3. Disk stalls | Random I/O freezes | Freeze disks under FoundationDB log and storage servers |
| 4. Network failures | Partial and full partitions | SQL node to FoundationDB, and between FoundationDB machines |
| 5. Node restarts | One at a time, unpredictable | SQL nodes and FoundationDB machines |
| 6. Zone outage | A whole availability zone | FoundationDB in `three_data_hall` mode across three zones, one of them lost |
| 7. Region outage | A whole region | **Not run.** Multi-region deployment is not part of v1.0. Reports must list this phase as not run. |

FoundationDB cannot do rolling upgrades between minor versions, because all its processes must switch together. Measure that interruption separately and publish it.

**Report per phase:** throughput against the baseline, latency at p50, p95 and p99, the `40001` rate and other errors, the longest period with no successful transaction, and the time from the end of the fault until throughput is back within 5% of the baseline.

**Pass or fail:** no acknowledged commit lost, no write applied twice, all TPC-C consistency conditions hold, and throughput recovers after every phase without anyone intervening. How far throughput may drop is one of the targets the owner sets after Milestone 7.

## 6. Sources

* CockroachDB, Performance under Adversity: https://www.cockroachlabs.com/performance-under-adversity/
* CockroachDB, seven phases explained: https://www.cockroachlabs.com/blog/database-testing-performance-under-adversity/
* CockroachDB, benchmarking overview and TPC-C guides (v25.4 documentation source): https://github.com/cockroachdb/docs/tree/main/src/current/v25.4
* YugabyteDB benchmarks: https://docs.yugabyte.com/stable/benchmark/
* TPC-C specification 5.11: http://www.tpc.org/tpc_documents_current_versions/pdf/tpc-c_v5.11.0.pdf
* Upgrading FoundationDB: https://github.com/apple/foundationdb/wiki/Upgrading-FoundationDB

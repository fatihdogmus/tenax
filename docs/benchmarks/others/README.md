# Tenax beside CockroachDB, YugabyteDB and PostgreSQL

**Question:** How far is Tenax from [the databases to beat](../../choices.md#the-databases-to-beat)?

`testkit bench-cluster` starts a cluster of each database on one machine, one after the other, and gives all of them the same work. Each run is a page in [runs](runs/), with a `.json` file that holds everything that was measured.

**All nodes share one machine and one disk.** So the numbers can only be compared with runs of the same setup. They show no real network cost, no large scale, and nothing about broken hardware.

## Run it

**Do not start a full run on the development machine:** it takes hours, and nothing else can run meanwhile. The [plan](../../plan/milestone-5.6.md#after-this-part) says when and where it runs. `--small` is fine at any time.

You need what the [other benchmarks](../README.md#run-the-benchmarks) need, and also Docker Compose, 32 processors, 40 GB of free memory and 20 GB of free disk. Do steps 1 to 3 there, then:

```sh
testkit/out/testkit-bench bench-cluster --tenax testkit/out/tenax
```

The first run downloads the images and builds the one of BenchBase. Then write under "What to improve next" on the new page, and commit the folder `docs/benchmarks`.

| Option | What it does |
|---|---|
| `--database NAME` | Only this database: `tenax-rocksdb`, `tenax-redwood`, `cockroach`, `yugabyte`, `yugabyte-range` or `postgres`. Can be given several times |
| `--only kv` | Only this work: `kv`, `ycsb`, `statements`, `tpcb` (only Tenax, four nodes), `scan` (Tenax and PostgreSQL, four Tenax nodes) or `sysbench` (four Tenax nodes by default; `--database` also takes the others) |
| `--small` | Little data and short rounds on a machine of any size, to see that everything works. Saves nothing |
| `--draft` | Also with uncommitted changes, on a busy machine or with other sizes (`--rows`, `--rounds`, `--seconds`, `--clients`). Saves nothing |

## The clusters

[compose.bench.yaml](../../../compose.bench.yaml) describes them all, with every version and limit.

| | Nodes | Copies of the data | Storage engine |
|---|---|---|---|
| Tenax, twice | 3 | 3 (`triple`) | `ssd-rocksdb-v1`, then `ssd-redwood-1` ([why these](../../choices.md#rocksdb-for-fault-tests-and-benchmarks)) |
| CockroachDB | 3 | 3 | its default |
| YugabyteDB, twice | 3 | 3 | its default |
| PostgreSQL | 1 | 1 | its default |

* **A node** has 8 processors of its own, 8 GB of memory, and a disk of 125 MB and 3,000 operations per second, for reads and again for writes. A node of Tenax is FoundationDB with 5.5 GB and the server with 2.5 GB, on the same 8 processors.
* **The last 8 processors** make the load. All clients go through HAProxy to one address, for every database.
* **Every commit waits for the disk.** YugabyteDB does not do that by default, so it has `durable_wal_write=true`.
* **Order of the keys:** YugabyteDB spreads primary keys by hash, so a range of keys means a scan of the table. The others keep keys in order. So it runs once with its default and once with `yb_use_hash_splitting_by_default = false`.
* **Isolation:** each has its default. Tenax is strictly serializable, CockroachDB serializable, YugabyteDB and PostgreSQL are at `READ COMMITTED`.
* **The clusters have no way out to the network,** and reports to the vendors are off.

What is not equal stands on the page of every run.

## The work

| | What runs | Measured by |
|---|---|---|
| KV | 1,000,000 rows with a value of 100 bytes. 64 clients read or write one row each time, with 0%, 50% and 95% reads | `pgbench` |
| YCSB | 1,000,000 rows of about 1 kB, 64 clients, workloads A, B, C, F and E, in this order, because only E adds rows. A few rows are used far more often than the others | BenchBase |
| Statements | The 23 statements of [keys](../keys/README.md), [lists](../lists/README.md), [filters](../filters/README.md) and [writes](../writes/README.md) on 100,000 rows, one client | `pgbench` |

There are three rounds, and a round of KV or YCSB takes 60 seconds. Transactions that fail with a serialization error are repeated up to 10 times, and the time counts from the first try.

**A run counts only if all data is right.** If one check fails, nothing is saved:

* KV: every write adds 1 to a row. After every round, the sum over the table must be the number of writes that `pgbench` saw confirmed.
* YCSB: after every workload, the table must hold the loaded rows and exactly the inserts that were confirmed, each with ten fields of full length.
* Statements: every database must give the same answer to each statement, and must hold the same rows after the writes. A statement that a database refuses is shown with its error.

## sysbench OLTP

`--only sysbench` runs sysbench's eight OLTP workloads in this order: `oltp_point_select`, `oltp_read_only`, `oltp_update_non_index`, `oltp_update_index`, `oltp_write_only`, `oltp_read_write`, `oltp_insert` and `oltp_delete`. It loads two `sbtest` tables with sysbench's own `prepare`; the short form has 10,000 rows per table and 5 seconds per workload, and the threads equal `--clients`. `oltp_insert` and `oltp_delete` run only in the last round, so the row counts before them stay fixed.

```sh
testkit/out/testkit-bench bench-cluster --tenax testkit/out/tenax --small --only sysbench
```

With no `--database`, it runs on the four-node Tenax cluster; `--database` also takes the others.

sysbench is under GPL-2.0-or-later and runs only as a separate, unmodified program from Debian's packages. None of its code or Lua scripts is in this repository; our tests only hold made-up numbers in the format of its output.

The command checks the data after loading and after every workload. It also plants the mistake that each check looks for inside a transaction, expects the check to find it, and rolls the mistake back:

* Before `oltp_insert`, every `sbtest` table has the loaded number of rows, `min(id) = 1`, `max(id) = N` and `N` distinct ids, and the two tables together hold `2N` rows.
* After `oltp_update_index`, the sum of `k` over both tables grew by exactly the number of transactions. `oltp_point_select`, `oltp_read_only` and `oltp_update_non_index` leave it unchanged.
* After `oltp_insert`, the two tables together hold exactly the number of transactions more rows.
* For `oltp_delete`, sysbench's `write` counter counts the deletes that found a row and `other` those that found none. `write + other = transactions`, and the two tables together lose exactly `write` rows.

In each run sysbench uses the default isolation level of each database: Tenax is strictly serializable (`TRANSACTION_SERIALIZABLE`), CockroachDB is serializable (`TRANSACTION_SERIALIZABLE`), and YugabyteDB and PostgreSQL run at `READ COMMITTED` (`TRANSACTION_READ_COMMITTED`). `raw_output` keeps what sysbench printed for each round.

## Reading the `.json` file

`raw_pgbench` is what `pgbench` printed, and `raw_summary` and `raw_histograms` are the files of BenchBase. Throughput is BenchBase's `Throughput`: its `Goodput` also counts requests from before the measured time.

`raw_log` sums up `pgbench`'s log, which has a line for each transaction and would be too large to keep. [read_log.sh](../../../testkit/bench/scripts/read_log.sh) makes it:

| Line | Meaning |
|---|---|
| `done SCRIPT COUNT RETRIED RETRIES` | Confirmed transactions of a script, how many of them were tried again, and how often in all. With 0% reads, script 0 writes. Otherwise script 0 reads and script 1 writes |
| `failed SCRIPT KIND COUNT RETRIES` | Transactions that were given up |
| `time MICROSECONDS COUNT` | How many confirmed transactions took this long, cut to three digits |

## Before this command

[2026-12-26](runs/2026-12-26-by-hand.md) was run by hand with one node each.

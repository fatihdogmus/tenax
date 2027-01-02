# Tenax beside CockroachDB, YugabyteDB and PostgreSQL

**Question:** How far is Tenax from [the databases to beat](../../choices.md#the-databases-to-beat)?

`testkit bench-cluster` starts a cluster of each database on one machine, one after the other, and gives all of them the same work. Each run is a page in [runs](runs/), with a `.json` file that holds everything that was measured.

**All nodes share one machine and one disk.** So the numbers can only be compared with runs of the same setup. They show no real network cost, no large scale, and nothing about broken hardware.

## Run it

**Do not start a full run on the development machine:** it takes hours, and nothing else can run meanwhile. The [plan](../../plan/milestone-5.7.md#after-this-part) says when and where it runs. `--small` is fine at any time.

You need what the [other benchmarks](../README.md#run-the-benchmarks) need, and also Docker Compose, 32 processors, 40 GB of free memory and 20 GB of free disk. Do steps 1 to 3 there, then:

```sh
testkit/out/testkit-bench bench-cluster --tenax testkit/out/tenax
```

The first run downloads the images and builds the one of BenchBase. Then write under "What to improve next" on the new page, and commit the folder `docs/benchmarks`.

| Option | What it does |
|---|---|
| `--database NAME` | Only this database: `tenax-rocksdb`, `tenax-redwood`, `cockroach`, `yugabyte`, `yugabyte-range` or `postgres`. Can be given several times |
| `--only kv` | Only this work: `kv`, `ycsb`, `statements`, `tpcb` (only Tenax, four nodes), `scan` (Tenax and PostgreSQL, four Tenax nodes), `sysbench` (four Tenax nodes by default; `--database` also takes the others) or `tpcc` (four Tenax nodes by default; `--database` also takes the others) |
| `--small` | Little data and short rounds on a machine of any size, to see that everything works. Saves nothing |
| `--draft` | Also with uncommitted changes, on a busy machine or with other sizes (`--rows`, `--rounds`, `--seconds`, `--clients`). Saves nothing |
| `--without-measuring` | Switch off the phases and the samples of Tenax, to see what measuring costs; implies `--draft` |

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
* **Isolation:** every database runs every workload at `SERIALIZABLE`, asked from the server. Tenax is strictly serializable. PostgreSQL's default room for predicate locks is too small for that, so it has `max_pred_locks_per_transaction = 6400`. YugabyteDB's default locks a whole tablet for such a transaction and [is not meant for them](https://docs.yugabyte.com/stable/reference/configuration/all-flags-yb-tserver), so it has `skip_prefix_locks=false`.
* **The clusters have no way out to the network,** and reports to the vendors are off.

What is not equal stands on the page of every run.

## The work

| | What runs | Measured by |
|---|---|---|
| KV | 1,000,000 rows with a value of 100 bytes. 64 clients read or write one row each time, with 0%, 50% and 95% reads | `pgbench` |
| YCSB | 1,000,000 rows of about 1 kB, 64 clients, workloads A, B, C, F and E, in this order, because only E adds rows. A few rows are used far more often than the others | BenchBase |
| Statements | The 23 statements of [keys](../keys/README.md), [lists](../lists/README.md), [filters](../filters/README.md) and [writes](../writes/README.md) on 100,000 rows, one client | `pgbench` |

There are three rounds, and a round of KV or YCSB takes 60 seconds. Transactions that fail with a serialization error are repeated up to 10 times, and the time counts from the first try.

**Functions of Tenax.** For each workload, the page shows which functions of Tenax used the processor. `perf` samples all its nodes together, 99 times a second and only in the first round, so the other rounds show whether that cost anything. FoundationDB's servers are not in it. Build Tenax with `--symbols`, or its functions have no names.

**Time of the clients.** The page compares the time that the clients waited with the time in the phases of the server, and says what the rest consists of. It also shows how busy the [watching task](../../server.md#tasks) of each server was. To see what measuring costs, run the same command with and without `--without-measuring`, in turns.

**A run counts only if all data is right.** If one check fails, nothing is saved:

* KV: every write adds 1 to a row. After every round, the sum over the table must be the number of writes that `pgbench` saw confirmed.
* YCSB: after every workload, the table must hold the loaded rows and exactly the inserts that were confirmed, each with ten fields of full length.
* Statements: every database must give the same answer to each statement, and must hold the same rows after the writes. A statement that a database refuses is shown with its error.

## sysbench OLTP

`--only sysbench` runs sysbench's eight OLTP workloads in this order: `oltp_point_select`, `oltp_read_only`, `oltp_update_non_index`, `oltp_update_index`, `oltp_write_only`, `oltp_read_write`, `oltp_insert` and `oltp_delete`. It loads two `sbtest` tables with sysbench's own `prepare`; the short form has 10,000 rows per table and 5 seconds per workload, and the threads equal `--clients`. `oltp_insert` and `oltp_delete` run only in the last round, so the row counts before them stay fixed.

```sh
testkit/out/testkit-bench bench-cluster --tenax testkit/out/tenax --small --only sysbench
```

With no `--database`, it runs on the four-node Tenax cluster; `--database` also takes the others. Two of them need help with the load:

* **CockroachDB** gives `SERIAL` columns large numbers, but sysbench looks for the ids from 1 to N. The command sets `sql.defaults.serial_normalization = 'sql_sequence_cached'`, so that they come from a sequence, of which each session takes 256 at a time.
* **YugabyteDB** gets its tables from one thread. When two sessions create a table at the same time, it can repeat one `CREATE TABLE` by itself and then refuse it, because the table already exists. The table is missing afterwards, and sysbench still reports success.

sysbench is under GPL-2.0-or-later and runs only as a separate, unmodified program from Debian's packages. None of its code or Lua scripts is in this repository; our tests only hold made-up numbers in the format of its output.

The command checks the data after loading and after every workload. It also plants the mistake that each check looks for inside a transaction, expects the check to find it, and rolls the mistake back:

* Before `oltp_insert`, every `sbtest` table has the loaded number of rows, `min(id) = 1`, `max(id) = N` and `N` distinct ids, and the two tables together hold `2N` rows.
* After `oltp_update_index`, the sum of `k` over both tables grew by exactly the number of transactions. `oltp_point_select`, `oltp_read_only` and `oltp_update_non_index` leave it unchanged.
* After `oltp_insert`, the two tables together hold exactly the number of transactions more rows.
* For `oltp_delete`, sysbench's `write` counter counts the deletes that found a row and `other` those that found none. `write + other = transactions`, and the two tables together lose exactly `write` rows.

In each run sysbench uses `SERIALIZABLE` on every database, asked from the server through the same connection it measures with. `raw_output` keeps what sysbench printed for each round.

## TPC-C derived

`--only tpcc` runs BenchBase's workload derived from TPC-C, unmodified: derived from TPC-C, unaudited, without keying and thinking times: a contention test, not comparable with published TPC results. It creates BenchBase's own TPC-C tables with all ten foreign keys and loads them; the short form has 1 warehouse, and the full form 10, with the terminals equal to `--clients`, the seconds of `--seconds`, and the plan's rounds, all on one load.

```sh
testkit/out/testkit-bench bench-cluster --tenax testkit/out/tenax --small --only tpcc
```

With no `--database`, it runs on the four-node Tenax cluster; `--database` also takes the others.

Every database gets the same tables, BenchBase's own for `POSTGRES`, and runs at `TRANSACTION_SERIALIZABLE`. BenchBase's type is `POSTGRES`, and `COCKROACHDB` for CockroachDB: a table without a primary key has a hidden column `rowid` there, which only that type leaves out. With `POSTGRES`, `history` stays empty and BenchBase still reports success. CockroachDB's own table file is not used, because it adds an index that no other database gets. BenchBase rolls back 1% of NewOrder transactions on purpose.

The command checks the twelve consistency conditions of TPC-C, in SQL, after loading and after every round:

1. Every warehouse's `w_ytd` equals the sum of its districts' `d_ytd`.
2. Every district's `d_next_o_id - 1` equals its greatest `o_id` and, when it has new orders, its greatest `no_o_id`.
3. Every district's `new_order` has no gap in `no_o_id`.
4. In every district, the sum of `o_ol_cnt` equals the number of `order_line` rows.
5. An order has `o_carrier_id` null exactly when `new_order` has a row for it.
6. Every order's `o_ol_cnt` equals the number of its `order_line` rows.
7. An order's `ol_delivery_d` is null exactly when its `o_carrier_id` is null.
8. Every warehouse's `w_ytd` equals the sum of its `history.h_amount`.
9. Every district's `d_ytd` equals the sum of its `history.h_amount`.
10. Every customer's `c_balance` equals the delivered `order_line.ol_amount` of its orders minus its `history.h_amount`.
11. In every district, orders minus new orders minus 2100 equals the sum of `c_delivery_cnt`, which still holds after a run: a delivery removes one row from `new_order` and raises one customer's `c_delivery_cnt` by one, and a new order adds one row to both tables.
12. Every customer's `c_balance + c_ytd_payment` equals the delivered `order_line.ol_amount` of its orders; `c_ytd_payment` is `float`, so it is rounded to two decimals as `numeric`.

After loading and after every round, every check runs without a planted mistake. After the last round, the command plants the mistake that each check looks for inside a transaction, expects the check to find it, and rolls it back. CockroachDB and YugabyteDB do not roll back a dropped foreign key, so there the command adds it again. The checks also compare the loaded row counts and the confirmed transactions: for W warehouses, warehouse has W rows, item 100,000, stock 100,000 W, district 10 W, customer 30,000 W, `oorder` 30,000 W + completed NewOrder, `history` 30,000 W + completed Payment, and the database has ten foreign keys. The loader does not retry and hides failed batches, so the checks after loading catch a partial load.

BenchBase repeats a transaction only after 40001. It gives one up after a deadlock (40P01), which YugabyteDB reports often, and counts it as an unexpected error. The command reads these from BenchBase's log and shows them in their own column. A round is refused if any transaction kind has another unexpected error, or if NewOrder or Payment completed none; the command also refuses a non-zero BenchBase exit status and a missing result file. `raw_summary` and `raw_histograms` keep BenchBase's files for each round.

## Reading the `.json` file

`raw_pgbench` is what `pgbench` printed, and `raw_summary` and `raw_histograms` are the files of BenchBase. Throughput is BenchBase's `Throughput`: its `Goodput` also counts requests from before the measured time.

`raw_log` sums up `pgbench`'s log, which has a line for each transaction and would be too large to keep. [read_log.sh](../../../testkit/bench/scripts/read_log.sh) makes it:

| Line | Meaning |
|---|---|
| `done SCRIPT COUNT RETRIED RETRIES` | Confirmed transactions of a script, how many of them were tried again, and how often in all. With 0% reads, script 0 writes. Otherwise script 0 reads and script 1 writes |
| `failed SCRIPT KIND COUNT RETRIES` | Transactions that were given up |
| `time MICROSECONDS COUNT` | How many confirmed transactions took this long, cut to three digits |

## Before this command

[2026-12-26](runs/2026-12-26-by-hand.md) was run by hand with one node each. Each database ran at its default level then, YugabyteDB and PostgreSQL at `READ COMMITTED`.

# Tenax benchmarks

Tenax runs the same kinds of benchmarks CockroachDB and YugabyteDB publish, so that its results can be read next to theirs. `docs/PLAN.md` says when each one runs; this file says what it is and how to run it fairly.

## 1. Rules

1. **Correct first.** A run counts only if its consistency checks pass afterwards. A fast run that loses or duplicates data is a failed run.
2. **Published numbers are a reference, not a target.** The owner sets targets after Milestone 7, from measured data. Nobody tunes for a benchmark before then.
3. **No special cases.** Never detect a benchmark's tables or queries in engine code. Anything tuned for a run must be a documented setting any user can change.
4. **Compare like with like.** Only put two results side by side if machine type, machine count, copies of the data, data size and client settings match, or the differences are listed next to the numbers. Count FoundationDB's machines as part of Tenax's cluster: the other systems store data on the same machines that run SQL.
5. **Publish everything needed to repeat a run:** versions, machine types, configuration, exact commands, raw output, and runs that went badly.
6. **Always report the retry rate.** Tenax answers contention with `40001` where others wait on locks. Report successful transactions per second, latency at p50, p95 and p99 **including retries**, the `40001` rate and the rate of other errors.
7. **Name TPC workloads honestly.** Ours are "derived from TPC-C" and "derived from TPC-H", unaudited, and not comparable to published TPC results.

## 2. Where runs happen

| Place | Used for | Numbers may be used for |
|---|---|---|
| GitHub-hosted CI | Tiny data sizes, to show the benchmarks still work. Measures the previous and the new commit in the same job, because hosted machines vary too much to compare across jobs. | Catching large regressions |
| Development machine | Larger runs before milestone gates, with all nodes sharing one machine | Tracking Tenax against itself |
| Rented cloud machines | Runs that match the published setups | Comparing with other databases, and publishing |

Rented machines cost money. The owner approves each round, with its expected cost, before anything is started.

On rented machines, run vanilla PostgreSQL 18 and YugabyteDB with the same tools and settings as Tenax. A side-by-side run is better evidence than a vendor's published number.

FoundationDB's `triple` mode keeps three copies, like the published results, but needs at least four machines to survive losing one, and is recommended for five or more. Use `triple` on three machines only for throughput comparisons, and say that it is not fault tolerant there. Fault runs use at least five.

## 3. Workloads

| Workload | Why | Tool | Works from |
|---|---|---|---|
| **KV** (0%, 50% and 95% reads) | Cost of a single-row read or write, and scaling as machines are added. CockroachDB uses KV 95 for its scaling results; YugabyteDB publishes single-row inserts and selects. | `pgbench` with custom scripts and `--max-tries` | Milestone 4 |
| **YCSB** (A, B, C, E, F) | Standard mixes of reads, updates, inserts and short scans, with skewed keys | BenchBase | Milestone 4 |
| **sysbench OLTP** (`point_select`, `read_only`, `read_write`, `write_only`, `insert`, `update_index`, `update_non_index`, `delete`) | Shows which kind of statement is slow. Both vendors run it. | `sysbench` | Milestone 5 |
| **TPC-C derived** | The main result: realistic orders and payments, with contention. Both vendors lead with it. | BenchBase | Milestone 5 |
| **TPC-B-like** | PostgreSQL's own default benchmark; very high contention | `pgbench` | Milestone 5 |
| **Performance under faults** (Section 5) | Speed while things break | TPC-C derived workload plus the Milestone 4 chaos harness | Milestone 7, complete in Milestone 14 |
| **TPC-H derived** | Join planning | BenchBase | Milestone 13 |

Notes:

* **TPC-C:** For headline results use the specification's keying and thinking times (BenchBase's `preExecutionWait` and `postExecutionWait`, commented out in its sample file). They cap throughput at 12.86 tpmC per warehouse, and **efficiency** is the share of that cap achieved. The result is the largest number of warehouses that stays at or above 85% efficiency. Runs without waits are contention stress tests; label them so.
* **TPC-C checks:** `tenax-testkit` runs the specification's consistency conditions as SQL after every run. BenchBase does not do this itself.
* **YCSB:** BenchBase sets the mix with weights. Workload D is left out because it reads the newest rows most often, which BenchBase cannot do.
* **sysbench** already treats `40001` as retryable; include its ignored-error count in the retry rate. It creates its secondary index after loading. Until online index builds exist (Milestone 8), create the index first or keep tables small.
* **TPC-H:** Queries longer than FoundationDB's 5-second limit fail in v1.0. Use a data size at which all queries fit, use it to compare Tenax plans with each other, and do not publish it as a comparison with analytical databases.
* **Not adopted:** TPC-E, TPC-DS and vector benchmarks. They test things v1.0 does not aim at.

### Tools and licences

| Tool | Licence | Use |
|---|---|---|
| [BenchBase](https://github.com/cmu-db/benchbase) | Apache-2.0 | Run unmodified. Its latest tagged release is old, so pin a commit. It already retries `40001`. |
| `pgbench` | PostgreSQL | From the pinned PostgreSQL 18 |
| [sysbench](https://github.com/akopytov/sysbench) | GPL-2.0 | Run as a separate program. Never copy its code or scripts into this repository. |

**Do not copy CockroachDB's benchmark code** (`pkg/workload`, `roachtest`). Its licence is source-available, not open source. Read it for ideas only. The same licence sets conditions on running CockroachDB and on disclosing benchmarks of it, so compare against its published numbers unless the owner decides otherwise.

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

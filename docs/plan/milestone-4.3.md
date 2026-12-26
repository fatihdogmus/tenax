# Milestone 4.3: Moving Data, Large Data & the First Benchmarks

[Back to Milestone 4](milestone-4.md)

* **Locality report:** a command of `tenax-server` that shows how each table and index is spread over FoundationDB's shards, and which ranges are hot.
* **Scaling FoundationDB under load:** add storage processes (scale-out), and exclude them (scale-in), while clients write all the time.
* **Large runs without faults** on a real FoundationDB, because faults keep the data small ([why](../testing.md#simulation-generated-input-and-model-checking)).
* **Benchmarks on three servers ([docs/benchmarks](../benchmarks/README.md)):** Extend `testkit bench`, which measures one server, to a cluster: start it, load, run, check, and write one page per run. Pin the tools. First workloads: KV and YCSB. Record results; do not tune for them. It also measures [CockroachDB and YugabyteDB](../choices.md#the-databases-to-beat) instead of [by hand](../benchmarks/others/README.md), and `pgbench` measures the time of every statement, also of large queries.

## Exit criteria

* [ ] Unmodified schemas (zero manual shard keys) spread across ≥3 FDB storage servers in the locality report.
* [ ] Live storage-node addition and exclusion complete under load with only retryable client errors.
* [ ] After each move of data, FoundationDB's own consistency check runs to the end and finds nothing.
* [ ] [Large runs without faults](../testing.md#simulation-generated-input-and-model-checking) load several gigabytes, go just below and just above every limit, and split ranges on the way. Everything that was acknowledged is read back unchanged.
* [ ] KV and YCSB run to completion against the 3 SQL nodes, on the RocksDB engine and on `ssd`, with result files committed.

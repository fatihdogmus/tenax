# Milestone 4: Partition Tolerance, Failover & Rebalancing Proof (DST + Real Cluster)

[Back to the plan](README.md)

Executed early so distributed failure semantics are hardened before complex relational execution lands.

* **Multi-node Blood DST partition gate:** Run bank-transfer (conservation of balance), append-only linearizability (every acknowledged write readable; zero unacknowledged duplicates), unique-constraint, and concurrent-DDL workloads across 3–5 simulated Tenax nodes under `std.Tape`-driven asymmetric partitions, blackholes, coordinator/storage latency spikes, clock skew, `commit_unknown_result` storms, and SQL-node crashes, verified by a strict-serializability checker with automatic shrinking to `bt1_` replay tokens.
* **Real-cluster Jepsen-style chaos harness (`tenax-testkit`):** Deploy a replicated multi-process FDB 8.0.1+ cluster (double/triple redundancy, 3+ coordinators, 5+ storage servers, [RocksDB engine](../choices.md#rocksdb-for-fault-tests-and-benchmarks)) and 3 stateless `tenax-server` nodes behind a TCP load balancer in Docker Compose. Inject real network partitions (`iptables`/`tc`/netns):
  * Minority vs. majority FDB coordinator splits (verify quorum keeps serving; minority fails closed; zero split-brain).
  * Asymmetric SQL-node ↔ FDB partitions and packet blackholes mid-commit (verify `commit_unknown_result` marker + `08007` fail-closed behavior).
  * Process kills (`SIGKILL`) and freezes (`SIGSTOP`/`SIGCONT`) on FDB storage servers, TLogs, coordinators, and SQL nodes.
* **One address for clients ([ADR-0077](../decisions/0077-one-address-through-haproxy.md)):** An image of Tenax, and HAProxy in Docker Compose with [our configuration](../architecture.md#how-clients-reach-a-server). The health check tells "leaving" (404) from "gone", and a server that is told to stop goes on accepting clients for a short time that can be set. All tests of this milestone go through HAProxy.
* **Locality & rebalancing proof:** Build the `tenax-server` locality report command showing per-table/per-index FDB shard distribution and hot ranges; run live scale-out (add storage processes) and scale-in (exclude storage processes) under continuous load.
* **Benchmark runner ([BENCHMARKS.md](../BENCHMARKS.md)):** Pin the tools and build the `tenax-testkit` runner (start cluster, load, run, check, write one result file). First workloads: KV and YCSB. Record results; do not tune for them.

## Exit criteria

* [ ] Multi-node Blood DST partition gate passes across the fixed CI seed suite (plus an extended nightly randomized seed budget) with zero strict-serializability violations.
* [ ] Real-cluster Jepsen-style partition and fault schedule holds all invariants across minority/majority splits, asymmetric blackholes, and process kills.
* [ ] After each fault run and each move of data, FoundationDB's own consistency check (the `consistencycheck` role of `fdbserver`) runs to the end and finds nothing. So a wrong result can be blamed on the right program.
* [ ] For every kind of FoundationDB process that is killed, the test records how long clients are stuck, from the last commit before to the first one after. The defaults for waiting in the queue and for repeating are longer than the usual pause. One user [measured about five seconds](https://forums.foundationdb.org/t/5077), although the recovery itself took less than half a second.
* [ ] FoundationDB is frozen for a short time while more work arrives than the servers can do. Afterwards the rate of finished statements returns to what it was, without help. A commit that was cancelled after it was sent never gets `57014` ([ADR-0053](../decisions/0053-bounded-statement-queue.md)).
* [ ] Statements are cancelled through the load balancer, and each one ends early, whichever server the request reaches.
* [ ] Killing a SQL node drops only its own sockets; other SQL nodes continue uninterrupted.
* [ ] While clients connect all the time through HAProxy, each Tenax server is stopped and started again in turn. No new connection fails, and no statement that is running is cut before the shutdown timeout.
* [ ] A Tenax server's machine vanishes without closing its connections. Its clients get an error soon and not after minutes, and can connect again. A server that is only slow for a moment keeps its sessions.
* [ ] A Tenax server that is added under load gets its share of new connections, without a change of the configuration and without being flooded.
* [ ] The same load runs through PgBouncer in transaction mode, beside the application, also with prepared statements and cancelled statements.
* [ ] Unmodified schemas (zero manual shard keys) spread across ≥3 FDB storage servers in the locality report.
* [ ] Live storage-node addition and exclusion complete under load with only retryable client errors.
* [ ] KV and YCSB run to completion against the 3 SQL nodes, on the RocksDB engine and on `ssd`, with result files committed.
* [ ] [Large runs without faults](../testing.md#simulation-generated-input-and-model-checking) load several gigabytes, go just below and just above every limit, and split ranges on the way. Everything that was acknowledged is read back unchanged.

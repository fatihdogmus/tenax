# Milestone 4.2: Network Splits, Kills & Freezes

[Back to Milestone 4](milestone-4.md)

The same promises are tested twice: in simulation, which finds rare orders and repeats them, and on a real cluster, which shows what the simulation got wrong.

* **Workloads, shared by both:** bank transfer (conservation of balance), append-only linearizability (every acknowledged write readable; zero unacknowledged duplicates), unique constraints, which are only primary keys until [Milestone 5.1](milestone-5.1.md), and concurrent DDL.
* **Multi-node Blood DST partition gate:** Run them across 3–5 simulated Tenax nodes under `std.Tape`-driven asymmetric partitions, blackholes, coordinator/storage latency spikes, clock skew, `commit_unknown_result` storms, and SQL-node crashes, verified by a strict-serializability checker with automatic shrinking to `bt1_` replay tokens.
* **Real-cluster Jepsen-style chaos harness (`tenax-testkit`):** Deploy a replicated multi-process FDB 8.0.1+ cluster (double/triple redundancy, 3+ coordinators, 5+ storage servers, [RocksDB engine](../choices.md#rocksdb-for-fault-tests-and-benchmarks)) and 3 stateless `tenax-server` nodes behind HAProxy in Docker Compose. Inject real network partitions (the `arp` and `route` tables of one container's own network):
  * Minority vs. majority FDB coordinator splits (verify quorum keeps serving; minority fails closed; zero split-brain).
  * Asymmetric SQL-node ↔ FDB partitions and packet blackholes mid-commit (verify `commit_unknown_result` marker + `08007` fail-closed behavior).
  * Process kills (`SIGKILL`) and freezes (`SIGSTOP`/`SIGCONT`) on FDB storage servers, TLogs, coordinators, and SQL nodes.
* **The judge of real runs:** the [history checker](../testing.md#the-history-checker) reads a record from the real cluster too, with the versionstamp of each commit.

## Exit criteria

* [x] Multi-node Blood DST partition gate passes across the fixed CI seed suite (plus an extended randomized seed budget in the deep tests) with zero strict-serializability violations.
* [x] Real-cluster Jepsen-style partition and fault schedule holds all invariants across minority/majority splits, asymmetric blackholes, and process kills.
* [x] The harness finds a lost write and a write applied twice when each is built in on purpose.
* [x] After each fault run, FoundationDB's own consistency check (the `consistencycheck` role of `fdbserver`) runs to the end and finds nothing. So a wrong result can be blamed on the right program.
* [x] For every kind of FoundationDB process that is killed, the test records how long clients are stuck, from the last commit before to the first one after. The defaults for waiting in the queue and for repeating are longer than the usual pause. One user [measured about five seconds](https://forums.foundationdb.org/t/5077), although the recovery itself took less than half a second.
* [x] FoundationDB is frozen for a short time while more work arrives than the servers can do. Afterwards the rate of finished statements returns to what it was, without help. A commit that was cancelled after it was sent never gets `57014` ([ADR-0053](../decisions/0053-bounded-statement-queue.md)).

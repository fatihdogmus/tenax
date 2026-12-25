# Milestone 10: Pure-Blood FDB 8.0 Wire Client (`tenax-fdb-wire`) & Full-Stack `fdbserver` 8.0 Simulation

[Back to the plan](README.md)

**Runs as a parallel track.** It depends only on the `KvStore` interface and the Milestone 4 suites, and touches only `tenax-fdb-wire` and `tenax-testkit`, so it may start after Milestone 4 and run alongside Phases 2 and 3. No Phase 3 milestone waits for it except Milestone 14.

* **Scope 2 — Pure-Blood FDB 8.0 Wire Client (`tenax-fdb-wire`):**
  * Implement the FDB 8.0.x wire protocol natively in pure safe Blood over `needs { Net, Clock, Tasks }`, taking high-level architectural inspiration from `libfdb_c` and `fdbgo` (cluster-file parsing, coordinator discovery, client-DB-info tracking, key-location cache, GRV/commit proxy routing, conflict-range serialization, versionstamp mutations, and retry loops) while deriving exact binary RPC framing from FDB 8.0.x source.
  * Keep `tenax-fdb-ffi` (`libfdb_c` 8.0.1+) permanently available via runtime configuration flag and as the differential test oracle.
* **Full-Stack `fdbserver` 8.0 C++20 Simulator Bridge:**
  * Build `tenax-fdb-sim`, a shared library that the released `fdbserver` loads through its `External` workload with the C API, so Tenax transaction, marker-recovery, sequence-epoch, and online-DDL workloads run directly inside its Buggify deterministic simulator.
  * Give each simulated SQL node its own OS thread and hand control over strictly in turn, so the engine keeps its direct style and the run stays deterministic ([ADR-0004](../decisions/0004-fdbserver-simulator-bridge.md)).
  * Run every seed twice and compare both FDB's `Unseed` and a hash of all events, because invariants alone do not reveal nondeterminism. Name the fault workloads in the test file and count what reaches Tenax.
  * This tests Tenax over `libfdb_c`. `tenax-fdb-wire` cannot run there, so `SimNet` stays its test.

## Exit criteria

* [ ] **FDB 8.0 RPC framing PBT** (`std.Tape`) passes round-trip and malformed-packet resilience tests for every supported FDB 8.0 wire message.
* [ ] **Stateful differential conformance PBT** (`tenax-fdb-wire` ↔ `tenax-fdb-ffi`) passes across randomized `std.Tape` transaction sequences against a live FDB 8.0.1+ cluster.
* [ ] **`SimNet` TCP-level DST** passes for `tenax-fdb-wire` under packet fragmentation, proxy failover, coordinator elections, and mid-commit TCP resets.
* [ ] The full Milestone 4 real-cluster Jepsen partition suite passes with `tenax-fdb-wire` enabled as the active backend.
* [ ] Full-stack `fdbserver` 8.0 Buggify simulation runs cleanly in CI (fixed seed pack) and nightly soak runs with zero strict-serializability, marker-safety, or online-DDL consistency failures.

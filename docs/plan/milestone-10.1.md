# Milestone 10.1: Tenax inside FoundationDB's Simulator

[Back to Milestone 10](milestone-10.md)

* **Full-Stack `fdbserver` 8.0 C++20 Simulator Bridge:** build `tenax-fdb-sim`, a shared library that the released `fdbserver` loads through its `External` workload with the C API, so Tenax transaction, marker-recovery, sequence-epoch, and online-DDL workloads run directly inside its Buggify deterministic simulator.
* Give each simulated SQL node its own OS thread and hand control over strictly in turn, so the engine keeps its direct style and the run stays deterministic ([ADR-0004](../decisions/0004-fdbserver-simulator-bridge.md)).
* Run every seed twice and compare both FDB's `Unseed` and a hash of all events, because invariants alone do not reveal nondeterminism. Name the fault workloads in the test file and count what reaches Tenax.
* The [history checker](../testing.md#the-history-checker) judges these runs too.
* A workload joins when its feature exists: transactions and marker recovery first, sequences after [Milestone 5.4](milestone-5.4.md), and online DDL after [Milestone 8](milestone-8.md).
* This tests Tenax over `libfdb_c`. `tenax-fdb-wire` cannot run there, so `SimNet` stays its test.

## Exit criteria

* [ ] Full-stack `fdbserver` 8.0 Buggify simulation runs cleanly in CI (fixed seed pack) and nightly soak runs with zero strict-serializability, marker-safety, or online-DDL consistency failures.
* [ ] Each seed gives the same `Unseed` and the same hash of events twice, and the run counts how many unknown commits and conflicts reached Tenax. A seed pack without any fails.
* [ ] The simulation finds a missing fence and a lost write when each is built in on purpose.

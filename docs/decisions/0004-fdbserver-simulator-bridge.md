---
status: accepted
date: 2026-12-24
decision-makers: owner
supersedes: ADR-0053
---

# ADR-0004: Load Tenax into FoundationDB's simulator as a shared library

## Context and problem

FoundationDB's server program, `fdbserver`, contains its own simulator. It runs a whole cluster on one thread and injects faults on purpose, a
mode called *Buggify*. We want to run Tenax inside it, to test SQL and storage together. The simulator may never block, but Tenax's code is
written in a direct style: a read is a call that returns a value. How does Tenax get into the simulator, and how do the two styles meet?

## Decision drivers

* The code under test must be the code that ships.
* The same seed must give the same run.
* The way in must survive upgrades of Blood and FoundationDB.

## Considered options

* **`thread`:** each simulated SQL node has its own operating system thread, and control is handed over strictly in turn
* **`fiber`:** each node has its own stack on the simulator's thread, and the library's thread-local memory is swapped at every switch
* **`machine`:** the engine is rewritten as an explicit state machine that never waits
* **Compile the workloads into `fdbserver`** ([ADR-0053](0053-workloads-inside-fdbserver.md)), as the first plan said

## Decision

We chose **a shared library that the released, unmodified `fdbserver` loads, with the `thread` way of waiting**. FoundationDB does not have to be
built, and `thread` needs nothing from Blood beyond its documented functions. This is work for Milestone 10.

* Every seed runs twice. Both FoundationDB's own check number (`Unseed`) and a hash of all events must be the same.
* The test file names the faults, and the run counts what reaches Tenax. A seed without unknown commit results says nothing about the code that
  handles them.

The details are in [testing.md](../testing.md#simulation-generated-input-and-model-checking) and in
[Milestone 10](../PLAN.md#milestone-10-pure-blood-fdb-80-wire-client-tenax-fdb-wire--full-stack-fdbserver-80-simulation).

### Consequences

* Good, because the engine needs no change, as long as clock, random numbers and storage reach it from outside.
* Good, because injected faults reached Blood and no money was lost or created in 24 runs of a bank transfer test.
* Bad, because handing over between threads costs about 3 ms per transfer more than `fiber`.
* Bad, because a third package has to call C ([ADR-0064](0064-three-ffi-packages.md)).
* Bad, because no lock may be held across a storage call if two nodes in one process can share it.
* Bad, because the FoundationDB client that we write in Blood cannot run there. It is tested on a simulated network instead.

### Confirmation

Milestone 10 ends only when a fixed set of seeds runs in CI, and long runs at night, without a violation.

## Pros and cons of the options

### `fiber`

* Good, because long runs were about a third faster.
* Bad, because it relies on the inside of Blood's runtime, which any upgrade can change. It stays the fallback.

### `machine`

* Bad, because every function that reads would be split at each read, and the tested code would no longer be the code that ships.

### Compile the workloads into `fdbserver`

* Bad, because FoundationDB would have to be built from source. The prototype showed that this is not needed.

## More information

All measurements, what was read in the source, and how to repeat them: [evidence/0004](evidence/0004-fdbserver-simulator-bridge.md). Its text
first appeared in commit `2c4d284`. It was put into this form in December 2026, and the decision did not change.

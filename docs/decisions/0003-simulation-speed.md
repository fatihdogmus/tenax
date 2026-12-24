---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0003: Run simulations in the interpreter, as many short seeds

## Context and problem

Tenax tests several SQL nodes together in a *deterministic simulation*: clock, network and storage are simulated, and one number, the *seed*,
decides everything that happens, so a failure can be repeated exactly. In Blood 0.0.22, tasks only take turns in this way in the interpreter,
which is far slower than compiled code. Is it fast enough, and how large may one simulated run be?

## Decision drivers

* Tasks must really be interleaved, or the tests find no mistakes between nodes.
* The runs have to fit into CI.

## Considered options

* **Interpreted runs with many short seeds**
* **Interpreted runs with a few long seeds**
* **Compiled runs**, where the nodes run one after another

## Decision

We chose **many short seeds in the interpreter**, because only the interpreter interleaves tasks, and one seed has room for little: it may build
64 MiB of memory in total, freed memory included. That was about 2,400 of the smallest possible transactions.

* Keep a seed at or below 1,000 transactions of this size.
* Work out how many seeds to run from the measured speed: about 1,000 small transactions per second in one process, and about 12,000 with 16
  processes on 32 CPUs.
* A run over the memory limit is *refused* (exit status 2), not failed. CI must treat it as a failure.

The details are in [testing.md](../testing.md#simulation-generated-input-and-model-checking).

### Consequences

* Good, because the same code runs in the simulation and in production.
* Good, because several processes add up almost fully.
* Bad, because the interpreter is about 600 times slower than a release build.
* Bad, because a long history of transactions does not fit into one run.
* Bad, because a transaction near FoundationDB's limit of 10 MB does not fit either. The simulated store needs smaller limits for such tests.
* Bad, because real transactions cost more than the measured ones. 1,000 per second is an upper bound.

### Confirmation

Milestone 2 measures the speed again with the real transaction layer. If too little is left to find real mistakes, the owner decides what to do.

## Pros and cons of the options

### A few long seeds

* Bad, because they hit the memory limit and then test nothing.

### Compiled runs

* Good, because they are hundreds of times faster.
* Bad, because each node runs to its end before the next one starts, so transactions never overlap.

## More information

All measurements, a formula for the time a set of seeds takes, and how to repeat them: [evidence/0003](evidence/0003-simulation-speed.md). Its
text first appeared in commit `2c4d284`. It was put into this form in December 2026, and the decision did not change.

Related: [ADR-0037](0037-generated-input-and-simulation.md) on why Tenax is tested this way.

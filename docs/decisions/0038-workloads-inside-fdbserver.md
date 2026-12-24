---
status: superseded by ADR-0004
date: 2026-12-24
decision-makers: owner
---

# ADR-0038: Compile the simulated workloads into FoundationDB's server

## Context and problem

FoundationDB's server program, `fdbserver`, contains its own simulator. It runs a whole cluster on one thread and injects faults on purpose,
a mode called *Buggify*. Running Tenax inside it would test SQL and storage together. Whether code written in Blood, the language of Tenax,
can run there at all was still an open question for the prototype. How does Tenax get into the simulator?

## Considered options

* **Compile the workloads into `fdbserver`**, through a C bridge

No other options were written down.

## Decision

We chose **to compile Tenax workloads (test programs that put load on the system) into the simulator of FoundationDB 8.0**, because it
checks storage and SQL from end to end under the simulator's faults.

* A *bridge* in `tenax-testkit`, code with a C interface, connects the two sides.
* The workloads cover transactions, the handling of commits with an unknown result, sequences and online schema changes.
* FoundationDB 8.0 dropped an older translation step for its source code, which was expected to make such builds cleaner.

This was planned for Phase 2, in Milestone 10. How it is planned today is in
[testing.md](../testing.md#simulation-generated-input-and-model-checking).

### Consequences

* Good, because Tenax would meet the same injected faults as FoundationDB itself.
* Bad, because FoundationDB has to be built from source. Such builds are too heavy for the hosted CI machines, so they have to be run by
  hand.
* Bad, because nobody yet knew whether Blood code can run inside the simulator.

### Confirmation

Milestone 10 had the exit criterion that the simulation runs cleanly, with a fixed set of seeds (starting numbers of the random choices) in
CI and longer runs every night.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

It was replaced after the prototype showed that a shared library, loaded by the released `fdbserver`, is enough, so FoundationDB does not
have to be built. See [ADR-0004](0004-fdbserver-simulator-bridge.md) and its
[evidence](evidence/0004-fdbserver-simulator-bridge.md).

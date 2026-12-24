---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0063, ADR-0070
---

# ADR-0037: Test with generated input, simulation and model checking by default

## Context and problem

Tenax runs on several nodes, handles many transactions at once and has to survive failures of the network and of machines. PostgreSQL's test
suite only checks SQL behaviour on a single server. How do we test by default?

## Decision drivers

* A failure must be small enough to understand, and it must happen again when we ask for it.
* Behaviour with several nodes and with faults has to be tested too.

## Considered options

* **Three methods by default:** property tests, deterministic simulation and model checking
* **Only examples chosen by hand**

## Decision

We chose **the three methods by default**, because examples chosen by hand are not enough where a general rule can be stated, and because
PostgreSQL's suite does not test several nodes or failures.

* **Property tests:** a rule is checked against generated input. A failure is *shrunk*, which means reduced to the smallest case that fails.
* **Deterministic simulation:** several nodes run with a simulated clock, network and store. A *seed*, the starting number of the random
  choices, repeats a run exactly.
* **Model checking:** `pkg/verify`, a package of Blood (the language Tenax is written in), goes through every state of a small protocol.

All three need one thing: clock, network, storage and random numbers reach the code only through interfaces that a test can replace. The
three methods are the default from Milestone 0 on. The throwaway prototype was exempt.

The details are in [testing.md](../testing.md#the-default-method) and in
[its part on simulation](../testing.md#simulation-generated-input-and-model-checking).

### Consequences

* Good, because a failure shrinks to a small case with a *replay token*, a short text that runs exactly that case again.
* Good, because faults such as cut networks and crashed nodes can be tested without real machines.
* Bad, because all code has to be written for this, and may not reach the clock or the network directly.
* Bad, because simulation with several nodes runs only in Blood's interpreter. It is slow, it has a memory limit and it cannot call C code
  ([ADR-0003](0003-simulation-speed.md)).
* Bad, because the simulated store is a stand-in, so it must be compared with a real FoundationDB again and again.

### Confirmation

CI, the checks that run on every push, must run the property tests, the model checks and a fixed set of simulation seeds
([workflow.md](../workflow.md#ci)). The exit criteria of the milestones name such tests.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0004](0004-fdbserver-simulator-bridge.md) on FoundationDB's simulator, [test first](../choices.md#test-first) on writing tests first
and [ADR-0051](0051-replay-commits.md) on checking simulated runs.

---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0055: Break real clusters before building complex SQL

## Context and problem

Tenax runs several SQL nodes on a FoundationDB cluster, and machines and networks fail. A simulation can inject such faults, but it does not
use real network connections or real processes. When in Phase 1 do we test failures on a real cluster?

## Considered options

* **Early:** in Milestone 4, before joins and indexes are built

No other options were written down.

## Decision

We chose **to test on real clusters early**, because the behaviour under distributed failures should be hardened before complex execution of
SQL arrives.

* The test cluster is a real FoundationDB cluster with copies of the data, plus three SQL nodes, all in containers.
* The faults are network splits, killed and frozen processes, and adding and removing storage machines.
* The same milestone also runs the simulation with faults. Both come before Milestone 5, which builds joins and indexes.

The details are in [PLAN.md](../PLAN.md) under Milestone 4 and in [testing.md](../testing.md#the-nine-layers).

### Consequences

* Good, because mistakes in the handling of failures can show up while the engine is still small.
* Bad, because joins, indexes and the rest of Milestone 5 wait until Milestone 4 is done.
* Bad, because this first proof cannot cover SQL features that are built later.
* Bad, because long runs on a real cluster are too heavy for the hosted CI machines. They are run by hand before each milestone is closed.

### Confirmation

Milestone 4 ends only when all invariants (rules that must always hold) hold on the real cluster under network splits, one-way loss of
packets and killed processes. Storage machines must also be added and removed under load with only errors that a client can retry.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

The plan runs such tests again in later phases, for example with the FoundationDB client that is to be written in Blood
([ADR-0041](0041-two-foundationdb-clients.md)).

Related: [ADR-0052](0052-generated-input-and-simulation.md) on simulation.

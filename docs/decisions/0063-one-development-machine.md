---
status: accepted
date: 2026-12-24
decision-makers: owner
supersedes: ADR-0061
---

# ADR-0063: Run everything that v1.0 needs on one development machine

## Context and problem

The earlier plan compared Tenax with other databases on rented cloud machines ([ADR-0061](0061-rented-machines.md)). Those cost money. This
is one person's project without a budget for hardware. What may the milestones, the stages of the plan, depend on?

## Decision drivers

* No *milestone gate*, the check that ends a milestone, may need money for hardware.
* Comparisons with other databases must still be fair.

## Considered options

* **Everything on the development machine**
* **Rented cloud machines** for comparisons and publishing

## Decision

We chose **the development machine for everything that v1.0 needs**, because this is one person's project without a budget for hardware. No
milestone gate may need rented machines.

* Every benchmark, or speed test, runs there before milestone gates.
* PostgreSQL 18 and YugabyteDB run on the same machine, one at a time, with the same tools, limits and number of data copies. PostgreSQL has
  one node, and the report says so. This is the comparison that counts.
* Rented machines stay optional, to compare with the numbers that vendors publish. The owner approves the expected cost first.

The machine, the sizes of the nodes and the rules for a run are in [BENCHMARKS.md](../BENCHMARKS.md).

### Consequences

* Good, because every milestone can be finished without spending money.
* Good, because the databases run under the same conditions.
* Bad, because all nodes share one machine and one disk. Such runs do not show real network cost, behaviour at large scale, or survival of
  hardware failure, and every report has to say so.
* Bad, because other work on the machine has to stop during a run, and other virtual machines on the same host can still affect results.
* Bad, because without a rented run our numbers do not match the setups of the published ones.

### Confirmation

Milestone 7 compares the databases on this machine, and ends only when the baselines are published with commands and raw output. Milestone 9
measures scaling with containers on this machine.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `dd7a8d0`.

Related: [ADR-0060](0060-published-benchmarks.md) on which benchmarks run.

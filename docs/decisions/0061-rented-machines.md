---
status: superseded by ADR-0063
date: 2026-12-24
decision-makers: owner
---

# ADR-0061: Compare with other databases on rented machines

## Context and problem

Tenax runs benchmarks, speed tests that are compared with those of other databases ([ADR-0060](0060-published-benchmarks.md)). On the
development machine all nodes of a cluster share one computer. The machines that run our automatic checks (CI) vary too much to compare one
job with another. Where should the comparisons with other databases happen?

## Considered options

* **Rented cloud machines** that match the published setups
* **Only the numbers that the other vendors publish**

## Decision

We chose **rented cloud machines**, because such runs can match the published setups.

* PostgreSQL 18 and YugabyteDB are to run there too, with the same tools and settings as Tenax. A side-by-side run is better evidence than a
  vendor's published number.
* The development machine is for tracking Tenax against itself before milestone gates, the checks that end a stage of the plan.
* Rented machines cost money. The owner approves each round, with its expected cost, before anything is started.

### Consequences

* Good, because the results can be compared with the published ones and can be published.
* Bad, because every round costs money and waits for the owner's approval.

## Pros and cons of the options

### Only the numbers that the other vendors publish

* Bad, because it is weaker evidence than running the databases side by side.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `b9a1be5`.

It was replaced because this is one person's project without a budget for hardware, so no milestone gate may need rented machines. See
[ADR-0063](0063-one-development-machine.md).

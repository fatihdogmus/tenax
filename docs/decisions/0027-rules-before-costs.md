---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0027: Plan by fixed rules first and by cost in Phase 3

## Context and problem

The *planner* decides how a query is run, for example which index to use and in which order to join tables. A *rule-based* planner follows
fixed rules. A *cost-based* planner estimates the cost of several plans with statistics about the data, and takes the cheapest
one. Which kind does Tenax have, and when?

## Considered options

* **Rules in Phase 1, costs in Phase 3**

No other options were written down.

## Decision

We chose **a rule-based planner in Phase 1 and a cost-based one in Phase 3**. The reason was not written down at the time.

Phase 3 adds two things, both in Milestone 13:

* `ANALYZE` collects statistics about each column, such as how many different values it has and which are the most common. They
  are stored in catalog tables in FoundationDB.
* The planner estimates costs with them, including what it costs to reach FoundationDB over the network.

The details are in [execution.md](../execution.md#planner).

### Consequences

* Good, because Phase 1 needs no statistics to plan a query.
* Bad, because until Phase 3 the order of joins and the choice of indexes are not informed by the data.
* Bad, because the planner has to be upgraded later.

### Confirmation

* Milestone 5 ends only when tests show that a query gives the same result with a full table scan and with an index.
* Milestone 13 ends only when the cost-based planner gives the same results as a full scan, does demonstrably better than the
  rule-based plans on a workload derived from the TPC-H benchmark, and is no slower on one derived from TPC-C.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0026](0026-pull-based-executor.md) on the executor that runs the plans.

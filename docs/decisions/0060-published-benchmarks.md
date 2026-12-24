---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0060: Run the benchmarks that CockroachDB and YugabyteDB publish

## Context and problem

Speed is measured from Phase 1 on. CockroachDB and YugabyteDB are distributed SQL databases that also speak PostgreSQL's protocol, and both
publish benchmark results. Which benchmarks should Tenax run?

## Decision drivers

* Results should be readable next to those of CockroachDB and YugabyteDB.
* A fast run that loses or duplicates data is a failed run.

## Considered options

* **The kinds of benchmarks that CockroachDB and YugabyteDB publish,** and one for speed under faults
* **Also TPC-E, TPC-DS and vector benchmarks**

## Decision

We chose **the same kinds that CockroachDB and YugabyteDB publish, so that results can be read next to theirs**. One more benchmark measures
speed while things break, such as disks that freeze or a network that splits.

* They range from single-row reads and writes to a workload derived from TPC-C, a standard benchmark of orders and payments.
* **Published numbers are a reference, not a target.** The owner sets targets after Milestone 7, from our own measurements.
* A run counts only if its consistency checks pass afterwards. Engine code never recognises a benchmark.
* TPC-E, TPC-DS and vector benchmarks are not adopted, because they test things that v1.0 does not aim at.

The workloads, tools and rules are in [BENCHMARKS.md](../BENCHMARKS.md).

### Consequences

* Good, because there are published results to hold ours against.
* Bad, because our TPC workloads are only *derived* from the standard ones and are not audited. They cannot be compared with official TPC
  results.
* Bad, because the benchmark under faults has to be our own implementation. CockroachDB says that its configurations cannot be run as they
  are outside its own tooling.
* Bad, because results are only comparable when machines, data and settings match, or the differences are listed next to the numbers.

### Confirmation

Milestone 7 ends only when baselines, the first results to compare later runs with, are published for every Phase 1 benchmark, with commands
and raw output. Milestone 14 publishes the report for v1.0.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `b9a1be5`.

Related: [ADR-0063](0063-one-development-machine.md) on where the runs happen.

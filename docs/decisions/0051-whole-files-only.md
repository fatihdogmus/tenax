---
status: superseded by ADR-0068
date: 2026-12-24
decision-makers: owner
---

# ADR-0051: Finish Phase 1 when whole test files pass

## Context and problem

Phase 1 is the first delivery of Tenax, planned as the core of SQL. Its compatibility with PostgreSQL is measured with PostgreSQL's own test
files, sorted into tiers ([ADR-0050](0050-three-tiers.md)). Tier A holds the files for Phase 1. When is Phase 1 compatible enough?

## Considered options

* **Whole files only:** every file of Tier A passes

No other options were written down.

## Decision

We chose **whole files as the only measure of compatibility**: Phase 1 is done, as far as PostgreSQL's tests go, when 100% of Tier A passes.

* The files run one after another and also in parallel.
* Row order may differ where a query has no `ORDER BY` ([ADR-0049](0049-two-comparison-modes.md)).
* The expected files stay unchanged, and the list of accepted differences is empty or approved by the owner.

The reason was not written down at the time.

The details were in [PLAN.md](../PLAN.md). Phase 1 also had other gates, for example for failures and for spreading data.

### Consequences

* Good, because the goal is plain: every file of the tier passes.
* Bad, because one statement that needs a feature of a later phase keeps its whole file from counting for Phase 1.

### Confirmation

Milestone 6 had the exit criterion that 100% of Tier A passes.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

It was replaced after the audit of the test files in Milestone 0 (commit `1e327f6`, [audit](../audit/tier-a-dependencies.md)). The audit
showed that whole files say little, because every file about joins, constraints or sequences also needs a later feature.
[ADR-0068](0068-core-statements.md) adds a count of single statements as a second gate.

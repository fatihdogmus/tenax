---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0069, ADR-0113, ADR-0114
---

# ADR-0013: Build Tenax in phases, correct first and fast later

## Context and problem

Tenax is a large piece of work: a SQL engine that should behave like PostgreSQL. Not all of it can be built at once. In which order is it
built, and when does speed become a goal?

## Considered options

* **Phases, correct first:** speed targets are set after Phase 1, from measurements
* **Hard speed targets from the start**

## Decision

We chose **phases, correct first**, because speed targets set at the start would be guesses. The rule is "make it work, make it right, make
it fast", in that order.

| Phase | What it delivers |
|---|---|
| 0 | A throwaway prototype from `psql` to FoundationDB ([ADR-0014](0014-throwaway-prototype.md)) |
| 1 | Core SQL for many short transactions, the first group of PostgreSQL's tests (Tier A), survival of failures, Docker Compose |
| 2 | Schema changes while writes go on, spreading of busy writes, a FoundationDB client in Blood, FoundationDB's simulator |
| 3 | The second group of tests (Tier B), a planner that compares costs, encrypted connections (TLS), permissions, backups, Kubernetes |

* Speed is measured from Phase 1 on. Targets are set only after Phase 1.
* Work stops after each milestone, a step inside a phase, until the owner approves.
* No document gives time estimates.
* Phase 1 was planned so that nothing in it needs a Tier B feature: the larger SQL features of Phase 3, such as `PL/pgSQL` (PostgreSQL's
  procedural language), triggers and window functions. The one exception in the plan was small needs that a first audit of the tests would
  find. The tiers are explained in [ADR-0050](0050-three-tiers.md).

The details are in [PLAN.md](../PLAN.md).

### Consequences

* Good, because speed targets rest on measured numbers.
* Good, because the owner can check and steer the work after every milestone.
* Bad, because until Phase 1 ends, no target says whether the engine is fast enough.
* Bad, because TLS, permissions, backups and the larger SQL features come only in Phase 3.
* Bad, because work waits for the owner after each milestone.

### Confirmation

Each milestone has exit criteria, the conditions to call it done. Milestone P ended only when the owner had approved the start of
Milestone 0. Milestone 7, the last one of Phase 1, is planned to end only when the owner has set speed targets.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

[ADR-0069](0069-part-of-arrays.md) later moved a small part of arrays and `row_number()` into Phase 1, because real applications need them.

Related: [ADR-0057](0057-gitea-and-keycloak.md) on the proof of Phase 1, and [ADR-0060](0060-published-benchmarks.md) on benchmarks.

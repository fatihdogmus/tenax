---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0052
---

# ADR-0036: Sort PostgreSQL's tests into three tiers, and list every accepted difference

## Context and problem

PostgreSQL's test suite ([ADR-0033](0033-postgresql-test-suite.md)) covers far more than the first version of Tenax will have. Some tests
are about how PostgreSQL stores data on disk, which Tenax does not copy at all. Which test files must pass, when, and what happens with a
difference that we accept?

## Decision drivers

* Each phase of the plan needs its own goal.
* A growing list of accepted differences must not hide that something got worse.

## Considered options

* **Three tiers of test files, and a ledger of accepted differences**

No other options were written down.

## Decision

We chose **three tiers and a ledger**, because the tiers give each phase its own set of files and name what will never be built:

| Tier | What it holds | Must pass |
|---|---|---|
| A | The core of SQL | In Phase 1 |
| B | The other logical features, such as procedures and triggers | In v1.0 |
| C | PostgreSQL's physical storage, lock-wait tests and the text of query plans | Never. Still tracked on the scoreboard |

* Only the owner may move a file to another tier. The files of each tier are listed in `testkit/tiers.toml`.
* An accepted difference in Tier A or B is written into the *ledger*, `testkit/ledger.toml`, with its reason, and the owner approves it.
* The scoreboard shows the size of the ledger next to the pass rate, so that a growing ledger cannot hide that something got worse.

The details are in [testing.md](../testing.md#regression-tiers) and [its part on the ledger](../testing.md#the-ledger-testkitledgertoml).

### Consequences

* Good, because Phase 1 does not wait for features that are planned for later.
* Good, because every accepted difference can be seen, with its reason.
* Bad, because a file has one tier as a whole, but many files mix features of several tiers
  ([audit](../audit/tier-a-dependencies.md)).
* Bad, because what Tier C tests will never be matched, for example the text that `EXPLAIN` prints.
* Bad, because every tier change and every ledger entry waits for the owner.

### Confirmation

Milestone 6 ends only when all of Tier A passes, and Milestone 13 when Tiers A and B pass, each with a ledger that is empty or approved by
the owner. Milestone 0 asks for the owner's approval of the list of tiers.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

A plan for after v1.0 moves PostgreSQL's isolation tests, which run several sessions at once, out of Tier C
([long transactions](../future/long-transactions.md)).

Related: [ADR-0035](0035-two-comparison-modes.md) on how output is compared, [whole files only](../choices.md#whole-files-were-not-enough) and
[ADR-0043](0043-core-statements.md) on the gates of Phase 1.

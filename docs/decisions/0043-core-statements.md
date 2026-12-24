---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0043: Count single statements as a second gate for Phase 1

## Context and problem

PostgreSQL's own tests are sorted into tiers: Tier A must pass at the end of Phase 1, the first usable version, and Tier B only
in Phase 3 ([ADR-0036](0036-three-tiers.md)). A *gate* is a condition that must be true before a phase counts as done. An
audit of the test files found that no file about joins, aggregates, subqueries, constraints, sequences, transactions or
`INSERT` can be in Tier A, because each one also has statements that need Tier B features. With whole files only, "all of
Tier A passes" would say almost nothing about these subjects. How do we measure them in Phase 1?

## Considered options

* **Count whole files only** ([whole files only](../choices.md#whole-files-were-not-enough)), the rule until then
* **Add a second gate that counts single statements**

## Decision

We chose **a second gate that counts single statements**, because whole files say little about joins, constraints or
sequences.

The first gate stays: every Tier A file must pass. The second gate counts the statements that need only Tier A in the
37 *core files*, where most of what the plan calls Tier A is found. There were 8,965 of them when this was decided.

* The owner sets the share that must pass at the start of Milestone 6. From then on it may never fall.
* It cannot be 100%, because some of these statements read rows that a Tier B statement wrote.
* A statement passes under the same rule as on the scoreboard: the order of rows is ignored where the query does not fix it.

The rules are in [testing.md](../testing.md#the-core-statements), and the files are listed in the
[audit of the tests](../audit/tier-a-dependencies.md).

### Consequences

* Good, because progress on joins, constraints and sequences is measured before Phase 3.
* Good, because the exit criteria of Milestones 3 and 5 use the same count, instead of naming whole files that cannot pass in
  Phase 1.
* Bad, because the gate accepts failing statements, and how many is not decided yet.
* Bad, because the count is not exact. The audit sees syntax and names but not types, so some counted statements may need
  more than Tier A.
* Bad, because the test runner needs one more step, which joins the audit with the scoreboard.

### Confirmation

Milestone 6 ends only when the owner's share of the core statements passes, and CI fails if the share ever falls.

## Pros and cons of the options

### Count whole files only

* Bad, because it says almost nothing about joins or constraints.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `9e86929`.

This record replaces [whole files only](../choices.md#whole-files-were-not-enough), because the audit showed that whole files leave most core SQL
unmeasured.

Related: [ADR-0035](0035-two-comparison-modes.md) on how test output is compared.

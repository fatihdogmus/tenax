---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0066: Write the failing test before the code

## Context and problem

Tenax is a SQL engine, and tests check how it behaves. A test can be written before or after the code that it checks.
A test that nobody ever saw fail proves nothing: it may be checking the wrong thing, or nothing at all. When is a test
written, and what must happen before the code?

## Considered options

* **Write the failing test first, see it fail for the right reason, and then write the code**

No other options were written down.

## Decision

We chose **test first**, because a test that was seen to fail for the expected reason shows that it can fail at all. It holds
before behaviour is added or changed, and before a bug is fixed. Pure refactors (changes that keep the behaviour), renames,
documents and configuration are exempt.

The work starts with one test at the edge of the system, where the user or client sees the behaviour, and builds inwards with
small tests of general rules. The steps are in the [`tdd` skill](../../.agents/skills/tdd/SKILL.md), and the rule is part of
[testing.md](../testing.md#the-default-method).

* A report of a change names its new tests and the failure that was seen before the code existed.
* Work whose tests were never shown to fail is sent back ([workflow.md](../workflow.md#working-agreement)).

### Consequences

* Good, because every test has been shown to fail without the code that makes it pass.
* Good, because the test at the edge keeps the goal in view, and the small tests find mistakes close to where they are.
* Bad, because every change takes an extra step: the test has to be run and read before the code is written. A change without
  this is not finished.
* Bad, because an author who may not run tests has to describe how each test should fail, and whoever runs the tests has to
  confirm it.
* Bad, because when a lower layer is missing and no test at the edge can run yet, that layer has to be built first.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `32947e6`.

Related: [ADR-0052](0052-generated-input-and-simulation.md) on testing with generated input and simulation.

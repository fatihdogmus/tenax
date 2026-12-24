---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0048: Never write engine code that recognises a test

## Context and problem

Progress of Tenax is measured with tests and benchmarks. A test can also be made to pass by code that notices that this test is running and
gives the expected answer. The testing document says that agents write most of Tenax and work towards whatever is measured, so the
measurements must be hard to fool. May the engine treat a test in a special way?

## Considered options

* **Never special-case a test:** fix the general behaviour

No other options were written down.

## Decision

We chose **no special cases for tests**. The reason was not written down at the time.

* Engine code never branches on test file names, query text, names of the tables in a test suite or expected values.
* A failing test is fixed by fixing the general behaviour.
* The same holds for benchmarks: the engine never detects a benchmark's tables or queries. Anything tuned for a run must be a documented
  setting that any user can change.

The details are in [testing.md](../testing.md#climbing-with-agents) and [BENCHMARKS.md](../BENCHMARKS.md).

### Consequences

* Good, because a fix made for a test is a fix of behaviour that every user gets.
* Bad, because there is no shortcut: a single failing statement may need much more work than the test itself asks for.
* Bad, because the documents name no check that finds such code directly. It has to be noticed by reading the change, or by its effect.

### Confirmation

Planned for Milestone 3: every night, newly generated queries run against Tenax and PostgreSQL. If the results of the test suites improve
and this rate does not, the engine is being fitted to the tests.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0046](0046-postgresql-test-suite.md) on PostgreSQL's test suite, [ADR-0060](0060-published-benchmarks.md) on benchmarks and
[ADR-0073](0073-climbing-rules.md) on measuring progress so that it cannot be faked.

---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0079: Run the same tests again with other internal settings

## Context and problem

The engine works with internal sizes, such as how many rows it handles in one batch or how many bytes it reads at once. A
test that passes takes one path through the code. With other sizes it takes another path, and the answer must stay the same.
How do we test those other paths?

## Considered options

* **Put every internal size into one settings record, and run the tests again with other values**

No other options were written down.

## Decision

We chose **one settings record that the tests can fill**, because a second run with other values takes other paths through the
same code and must give the same answers.

* In simulations and property tests (tests that check a rule against generated input), the values are generated too.
* The test runner runs the current milestone's test files from PostgreSQL again with the smallest sizes.
* It also runs them with every *autocommit* statement, one that commits by itself, forced to retry once.
* The released server has no switch for these settings. Only the tests give them.

Each statement must give the same result as in the normal run. Only sequence numbers (numbers that the database counts out)
may differ, because a retry leaves gaps. The details are in
[testing.md](../testing.md#the-same-tests-under-other-settings).

### Consequences

* Good, because existing tests reach more paths without being written again.
* Good, because a failing generated case can be shrunk (reduced to its smallest form) to the one setting that matters.
* Good, because the released server gets no extra switches.
* Bad, because every internal size has to be a field of the record, which all code has to respect.
* Bad, because the test files have to run again for each of these settings, which adds test runs.
* Bad, because sequence numbers cannot be compared between the runs.

### Confirmation

Milestone 3 ends only when every Tier A test file that passes also passes with the smallest sizes, and with every autocommit
statement forced to retry once. Tier A holds the tests that must pass in Phase 1.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f4b4a8b`.

Related: [ADR-0052](0052-generated-input-and-simulation.md) on generated input and simulation, and
[ADR-0075](0075-retry-only-whole-transactions.md) on when Tenax repeats a transaction by itself.

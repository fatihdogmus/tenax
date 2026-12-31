---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0076: Measure progress so that it cannot be faked or slide back

## Context and problem

Most of Tenax is written by agents, and they work towards whatever is measured. A measure such as the number of passing tests
can rise while other things get worse, and it does not say what to do next. What must our measurements do so that working
towards them gives a better engine?

## Decision drivers

* The measurements must say what to do next.
* They must be hard to fool.
* They must never slide back.

## Considered options

* **Seven rules for what is measured and checked**

No other options were written down.

## Decision

We chose **the seven rules**, because each one serves one of these aims. They are planned, and start in Milestones 3, 5 and 6:

* **Say what to fix next:** each run ends with a ranked list of causes of failing statements.
* **No statement goes backwards:** CI (the automatic checks on each change) fails if a statement that passed before fails now.
* **Queries nobody has seen:** in every run of CI, newly generated queries run against Tenax and PostgreSQL.
* **Count work, not time:** CI counts trips to FoundationDB, keys and bytes, and fails if a count rises without a reason.
  Times on shared CI machines vary too much.
* **Check the data after every test:** indexes, unique and foreign keys and the catalog (the data about tables) must agree.
* **Replay real applications:** statements recorded from them run against Tenax and PostgreSQL.
* **Break the code on purpose:** a change that no test notices shows code that is not really tested.

The full rules are in the table in [testing.md](../testing.md#climbing-with-agents).

### Consequences

* Good, because single statements are compared, so a fix cannot hide something else that broke.
* Good, because a rising rate on the test suites with a flat rate on new queries shows that the engine is being fitted to the
  tests.
* Good, because every failure of a new query is shrunk (reduced to its smallest form) into a small task.
* Bad, because a change that has to give up one passing statement has to name it and the reason, and the owner decides.
* Bad, because the unseen queries cost time in every run of CI, and can fail for a bug that the change did not cause.
* Bad, because these tools have to be built into the test runner and CI, which is work besides the engine itself.

### Confirmation

Milestone 3 ends only when CI has been shown to fail on a deliberately bad change of both kinds, and the scoreboard shows
what to fix next. Milestone 5 requires the data checker to find an index entry that was damaged on purpose. In Milestone 6,
each deliberate change that no test noticed has led to a new test or to a written reason.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `2922cfc`.

Related: [no special cases for tests](../choices.md#no-special-cases-for-tests), which forbids engine code that recognises a test, and
[planted bugs](../choices.md#planted-bugs) on breaking the code by hand until the tool of Milestone 6 exists.

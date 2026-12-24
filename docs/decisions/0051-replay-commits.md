---
status: accepted
date: 2026-12-24
decision-makers: owner
supersedes: ADR-0039
amended-by: ADR-0068
---

# ADR-0051: Check simulated runs by replaying the commits in FoundationDB's order

## Context and problem

In a simulation, several SQL nodes run many transactions against a simulated store while faults happen on purpose. Afterwards
we must check that the run was *strictly serializable*: the transactions behaved as if they ran one at a time, in an order
that agrees with real time. A checker such as Elle has to work out that order from what the clients saw. FoundationDB,
however, stamps every commit, and these *versionstamps* have one order. How do we check a simulated run?

## Considered options

* **A checker like Elle** ([ADR-0039](0039-elle.md)), the plan until then
* **Replay the commits in FoundationDB's order**

## Decision

We chose **replaying the commits**, because the order does not have to be guessed. This takes less code and is stricter than
a checker like Elle.

After a run, the checker takes the stamps from the simulated store and runs the committed transactions in that order on a
simple *reference database* in memory, which serves as the model of what is right. What the transactions read, what the
clients were told and the final contents must agree with the model. The list of checks is in
[testing.md](../testing.md#the-history-checker).

### Consequences

* Good, because the check is stricter than a checker like Elle: the order does not have to be guessed.
* Good, because it needs less code than a checker like Elle.
* Bad, because it needs the order from the store, so it works in the simulation.
* Bad, because numbers from sequences (numbers that the database counts out) are not compared. They do not follow the order of
  transactions ([ADR-0022](0022-sequence-blocks.md)).
* Bad, because the check is only as right as the reference database.

### Confirmation

The checker itself is tested. Milestone 2 ends only when it finds each of these mistakes, built in on purpose:

* a lost write;
* a write applied twice;
* a read from the wrong version;
* a store that ignores *read conflicts*, which means that it commits a transaction although what it read has changed;
* a transaction that misses a commit which finished before it began.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `ea975b6`.

This record replaces [ADR-0039](0039-elle.md), because FoundationDB's versionstamps give the order that a checker like Elle
has to work out.

Related: [ADR-0037](0037-generated-input-and-simulation.md) on simulation, and [ADR-0050](0050-serial-order.md) on judging
borrowed tests with several sessions.

---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0057
---

# ADR-0026: Execute queries with a closed set of pull-based operators

## Context and problem

The *executor* runs a query as a tree of *operators*, such as a table scan or a join. Tenax is written in Blood, which restricts *closures*:
small functions written in place that can use local variables. A closure in Blood is *second-class*. It can only be passed
straight into a call, and cannot be stored in a variable or a field. How are operators built and connected?

## Decision drivers

* It must fit Blood's rules for closures.
* It should not pay for *dynamic dispatch*: choosing at run time, through a pointer, which code to call.
* Rows should be passed on without copies, and without lifetime annotations spreading through the code.

## Considered options

* **Pull-based operators in a closed set**

No other options were written down.

## Decision

We chose **pull-based operators in a closed set**, because this follows Blood's rules for closures and needs no dynamic dispatch.

* *Pull-based* means that each operator asks the one below it for the next rows. This is often called the Volcano model.
* *Closed* means that one `enum`, a type that lists all its possible cases, names every operator.
* Rows travel in batches, and each batch owns the memory of its rows. An operator that only passes rows on or leaves some out hands over the
  whole batch. One that makes or keeps rows, such as a join or a sort, copies them.
* Lookups in FoundationDB are sent together and not one after another.

The details are in [execution.md](../execution.md#executor).

### Consequences

* Good, because calling an operator costs no dynamic dispatch.
* Good, because operators that only pass rows on do not copy them.
* Bad, because the others do.
* Bad, because every new operator has to be added to the one `enum`. Code outside the executor cannot bring its own operator.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Corrected with the owner's agreement on 2026-12-25. The record first said that all rows of a query are kept in one memory area, an *arena*, and are
referred to without copies. Blood refuses to pass such references from one operator to the next.

Related: [ADR-0005](0005-written-in-blood.md) on Blood, [ADR-0001](0001-fdb-callbacks.md) on starting many reads before waiting
for them, and [ADR-0027](0027-rules-before-costs.md) on the planner.

---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0083 (which serial order counts, and needless conflicts), ADR-0086 (which isolation tests Tenax must pass)
---

# ADR-0095: Tenax must fit the order of its commits, and may not fail a transaction for nothing

## Context and problem

Tests with overlapping transactions are judged by *serial order*: could the transactions have run one after the other
([ADR-0083](0083-serial-order.md))? So far any order is good enough, and it is enough that one transaction commits. A database that returns
old data can pass, and so can one that rejects nearly everything. PostgreSQL's 124 isolation tests also run in our runner
([ADR-0086](0086-isolation-suites.md)), but nobody had decided which of them Tenax must pass. What must Tenax show in these tests?

## Decision drivers

* Tenax promises more than some order: the order must follow real time ([ADR-0026](0026-always-strictly-serializable.md)).
* A correct Tenax must be able to pass, although it never waits for a lock.
* A useless Tenax must not be able to pass.

## Considered options

* **The order of the commits, and a reason for every conflict**
* **Any order, and at least one commit**, as for PostgreSQL

## Decision

We chose **the order of the commits**, because it is what Tenax promises, and because the test tool runs one step at a time, so this order is
known.

* **Order.** A transaction that writes takes its place at its commit. One that only reads takes its place at its first statement, where its
  [view of the data](0074-view-at-first-statement.md) begins. The reads and the final rows must be those of exactly this order on PostgreSQL.
* **Conflicts.** Every `40001` must have a reason: after the failed transaction began, another session committed a transaction that wrote.
* **PostgreSQL** itself is still judged by any order, because its weaker levels promise no more.
* **PostgreSQL's 124 isolation tests** fall into four groups. The lists are in [isolation-specs.md](../audit/isolation-specs.md).

| Group | Tests | What Tenax must do |
|---|---|---|
| 1. True as they are | 7 | Print the same text |
| 2. Judged by order | 40 | Pass the two rules above, in an adapted copy |
| 3. Table changes | 14 | Not decided. They need a rule of their own |
| 4. Nothing about Tenax | 63 | Nothing |

* Each test of groups 1 and 2 counts from the milestone that builds what it needs, starting with Milestone 3. The tests of group 2 are adapted
  at the same time. PostgreSQL's own files stay unchanged.

### Consequences

* Good, because old data and needless failures are noticed.
* Good, because PostgreSQL still decides which rows are right.
* Bad, because the second rule is loose: the other transaction may have written something unrelated. Needless conflicts of that kind need tests
  of their own.
* Bad, because 40 tests have to be adapted by hand, and a mistake there can hide a bug.

### Confirmation

The judge is tested with made-up runs: a stale read and a conflict without a reason must both fail, while the same stale read still passes under
the rule for PostgreSQL.

## Pros and cons of the options

### Any order, and at least one commit

* Good, because it is built already.
* Bad, because it lets a stale read pass, and a server that rejects all transactions but one.

## More information

If transactions may one day live longer than five seconds by moving to a newer view of the data, a transaction that only reads no longer has one
fixed place. The rule then has to allow every place between its first and its last statement.

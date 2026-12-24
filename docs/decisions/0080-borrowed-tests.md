---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0080: Borrow tests from other databases, but never their answers

## Context and problem

PostgreSQL's *regression suite*, its own set of tests, is how Tenax measures compatibility ([ADR-0046](0046-postgresql-test-suite.md)).
It does not cover every case. Other open projects have tests for some of the rest. May we use them, and what makes their results
trustworthy?

## Considered options

* **Take single files, keep the statements, and record every answer from PostgreSQL 18**
* **Take the files with the answers they expect**
* **Take over all of CockroachDB's SQL tests** ([ADR-0081](0081-all-cockroachdb-sql-tests.md))

## Decision

We chose **single files, with every answer recorded from PostgreSQL 18**. A file is taken only if it tests something that the regression
suite does not.

* The owner approves a file before it is taken.
* Only the statements are taken, without settings, hints and syntax that PostgreSQL lacks. Where the source expects something else than
  PostgreSQL gives, we find out why.
* Once recorded, the files are frozen: they do not change, like PostgreSQL's. Each names its source, and the `NOTICE` file lists them.
* They count in no *tier*, the groups into which PostgreSQL's tests are sorted. They have their own row on the scoreboard of test results.
* The sources so far are CockroachDB ([ADR-0005](0005-code-from-cockroachdb.md)) and YugabyteDB, whose code is under the Apache License 2.0
  except in the folders `managed/` and `troubleshoot/`.

Most of YugabyteDB's SQL tests are edited copies of PostgreSQL's, so only a few of its files are worth taking.

The rules are in [testing.md](../testing.md#borrowed-scenarios), and [PLAN.md](../PLAN.md) names the files.

### Consequences

* Good, because cases that PostgreSQL's suite lacks get tested.
* Bad, because every answer has to be recorded again.
* Bad, because a test with several sessions cannot be judged by PostgreSQL's text: PostgreSQL waits for locks and Tenax does not. It needs
  its own rule ([ADR-0083](0083-serial-order.md)).

### Confirmation

Milestone 5 ends only when all borrowed scenarios pass.

## Pros and cons of the options

### Take the files with the answers they expect

* Bad, because an answer can differ from PostgreSQL's. At least one of CockroachDB's wire scripts, tests of the messages between client and
  server, expects an error text that PostgreSQL does not send.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f4b4a8b`. Three tests with two sessions were added in
commit `9839d16`.

Related: [ADR-0047](0047-postgresql-as-oracle.md) on PostgreSQL deciding what is correct, and [ADR-0082](0082-citus-and-sqlsmith.md).

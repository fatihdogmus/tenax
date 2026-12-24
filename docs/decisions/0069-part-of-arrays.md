---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0013
amended-by: ADR-0112
---

# ADR-0069: Bring a small part of arrays and `row_number()` into Phase 1

## Context and problem

Phase 1, the first usable version, has to run the applications Gitea and Keycloak without changing them
([ADR-0057](0057-gitea-and-keycloak.md)). Arrays (values that hold a list of values) and window functions (functions that
compute over a group of rows and keep every row) were planned for Phase 3. The plan said that Phase 1 depends on nothing from
that later tier, Tier B, except what an early audit would find. The audit of the applications' SQL found that Keycloak, Gitea,
the JDBC driver (the Java library that connects to PostgreSQL) and `psql`'s `\d <table>` use arrays. One query of the driver
also uses `row_number()`, a window function that numbers rows. What do we do?

## Considered options

* **Bring a small part of arrays and `row_number()` into Phase 1**
* **Bring all of arrays into Phase 1** ([ADR-0070](0070-all-arrays.md))
* **Drop Keycloak from the proof of Phase 1** ([ADR-0072](0072-drop-keycloak.md))

## Decision

We chose **the small part**, because the applications, the driver and `\d <table>` need it. It is planned for Milestone 5. It
covers array values as constants, parameters and results, the few operators and functions that the audit saw, and
`row_number()`.

Array columns in users' tables, slices, changing single elements and everything else about arrays and window functions stay
in Phase 3. The exact list is in the [audit of the application SQL](../audit/application-sql.md), and in
[PLAN.md](../PLAN.md).

### Consequences

* Good, because Phase 1 then covers the array SQL that was seen from the two applications, the driver and `\d <table>`.
* Good, because other Java applications that look up tables or columns send the same queries to the catalog (the data about
  tables).
* Bad, because Phase 1 takes on work that was planned for Phase 3.
* Bad, because arrays work only in part until Phase 3. For example, a user's table cannot have an array column.
* Bad, because the test tiers still count both as Tier B, so the statements that use them are not part of what Phase 1 counts
  in PostgreSQL's tests.

### Confirmation

Milestone 5 ends only when the JDBC driver's metadata calls and `\d <table>` return the same as on PostgreSQL 18. Milestone 7
ends only when both applications pass their smoke tests, which are short checks that the main functions work.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `9e86929`.

This record changes one part of [ADR-0013](0013-phases-correct-first.md): the rule that Phase 1 needs nothing from Tier B.
The rest of that record stays.

The audit did not exercise every function of the two applications. Its list of what was left out is in the
[audit](../audit/application-sql.md).

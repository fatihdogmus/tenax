---
status: accepted
date: 2026-12-25
decision-makers: owner
amends: ADR-0013 (what Phase 1 needs from Tier B)
---

# ADR-0113: Foreign keys that are checked at `COMMIT` belong to Phase 1

## Context and problem

PostgreSQL normally checks a foreign key at the end of each statement. A *deferrable* one can be checked at `COMMIT` instead, so that a child may be
inserted before its parent. Django, the most used Python framework for web applications, creates every foreign key as `DEFERRABLE INITIALLY DEFERRED`. Milestone 7
runs Django's own test suite, but no milestone of the plan built this.

## Considered options

* **Deferrable foreign keys in Milestone 5,** with the other foreign keys
* **In Phase 3,** with the rest of Tier B
* **Accept the words and check at once**

## Decision

We chose **Milestone 5**: `DEFERRABLE`, `INITIALLY DEFERRED`, `INITIALLY IMMEDIATE` and `SET CONSTRAINTS`, for foreign keys. Deferrable `UNIQUE`, `PRIMARY KEY` and
`EXCLUDE` constraints stay in Phase 3.

It fits the design. A transaction's writes wait in memory until `COMMIT` ([ADR-0031](0031-write-buffer.md)), so a check just before the commit is an ordinary
check that runs later.

### Consequences

* Good, because without it no Django application gets through its first migration, and Django's test suite would report one gap many times.
* Good, because all permutations of a borrowed isolation test can run in Milestone 5, not only those without deferred constraints.
* Bad, because Phase 1 grows.
* Bad, because the list of checks still to do must follow savepoints: what is rolled back must not be checked.

### Confirmation

Milestone 5 ends only when generated statements with deferred foreign keys, savepoints and `SET CONSTRAINTS` give the same rows and errors as PostgreSQL 18.

## Pros and cons of the options

### In Phase 3

* Bad, because Milestone 7 would run Django's tests before Tenax can create Django's tables.

### Accept the words and check at once

* Bad, because a correct program would get an error for inserting a child first.

## More information

Seen in the [recordings of twelve applications](evidence/0112-applications.md). The proof of the foreign key protocol
([ADR-0077](0077-foreign-key-reference-key.md), [ADR-0110](0110-children-key.md)) must cover a check that runs at the end of a transaction.

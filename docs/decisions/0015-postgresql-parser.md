---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0015: Parse SQL with PostgreSQL's own parser

## Context and problem

Tenax is meant to accept the same SQL as PostgreSQL and to report the same syntax errors. A *parser* is the part that reads SQL text and
turns it into a tree that the rest of the server can work with. PostgreSQL's parser is available outside PostgreSQL as a C library,
`libpg_query`. Should Tenax use it, or have its own parser?

## Considered options

* **`libpg_query`**, PostgreSQL's own parser as a C library
* **A parser that Tenax writes and maintains itself**

## Decision

We chose **`libpg_query`**, because it avoids three things: a grammar that slowly drifts away from PostgreSQL's, syntax errors that
do not match PostgreSQL's, and the work of maintaining a parser. We accept the C dependency and keep it isolated in its own package.

How the library is linked and how its tree is converted is a separate record, [ADR-0002](0002-parser-linking.md).

The details are in [postgres-compatibility.md](../postgres-compatibility.md#the-parser).

### Consequences

* Good, because Tenax parses SQL with PostgreSQL's own grammar.
* Bad, because part of the engine now depends on C code, and one package has to call it ([ADR-0064](0064-three-ffi-packages.md)).
* Bad, because the library returns only the message and position of a parse error. The error code and the extra lines have to be
  recovered by other means ([ADR-0040](0040-exact-errors.md)).
* Bad, because the PostgreSQL version follows the library. PostgreSQL 18.6 is the version whose grammar it has, and Tenax moves only
  when the library moves ([ADR-0065](0065-postgresql-18-6.md)).
* Bad, because the interpreter that runs our simulations cannot call C. Simulated workloads cannot start from SQL text.

### Confirmation

The prototype (Milestone P) ended only when `psql` could create a table, insert a row and select it through `libpg_query` and a real
FoundationDB cluster.

## Pros and cons of the options

### A parser of our own

* Good, because there would be no C dependency for parsing.
* Bad, because its grammar and syntax errors could differ from PostgreSQL's.
* Bad, because Tenax would have to maintain it.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0002](0002-parser-linking.md) on linking the library, [ADR-0040](0040-exact-errors.md) on errors,
[ADR-0065](0065-postgresql-18-6.md) on the PostgreSQL version. The measurements on the library are in
[evidence/0002](evidence/0002-parser-linking.md).

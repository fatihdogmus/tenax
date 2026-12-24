---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0008: Take types, functions and operators from PostgreSQL's catalog files

## Context and problem

A SQL engine has to know which types, functions and operators exist, and how values are converted from one type to another.
PostgreSQL's source code holds this in data files, `src/include/catalog/*.dat`. PostgreSQL shows the same facts to users in its
*catalog*: system tables such as `pg_type` and `pg_proc`. Each entry has an *OID*, a fixed number that identifies it. Where does Tenax
get this knowledge from?

## Considered options

* **PostgreSQL's catalog files**

No other options were written down.

## Decision

We chose **PostgreSQL's catalog files**. The reason was not written down at the time.

* The files of the pinned PostgreSQL version ([ADR-0075](0075-postgresql-18-6.md)) are read when Tenax is built. They fill Tenax's
  `pg_catalog`, and they drive the part that works out what each name and operator in a statement means.
* The code behind a function or operator is written in Blood and is registered under its PostgreSQL OID.
* Calling an OID that has no code gives a clear error that names it, with the code `0A000` ("feature not supported"). It never gives a
  silently wrong result.

The details are in [postgres-compatibility.md](../postgres-compatibility.md#types-functions-and-operators).

### Consequences

* Good, because types, functions, operators and casts have the same names and OIDs as in PostgreSQL.
* Good, because a missing function is visible to the user as an error.
* Bad, because the files only describe the functions. Every function and operator still needs its own code in Blood.
* Bad, because `pg_catalog` can list a function that Tenax cannot run yet.
* Bad, because the catalog data belongs to one PostgreSQL version, and it changes when that version changes.

### Confirmation

Milestone 2 ends only when `SELECT typname FROM pg_type` and `SELECT proname FROM pg_proc` return exactly the data that the files hold.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0007](0007-postgresql-parser.md) on the parser, [ADR-0075](0075-postgresql-18-6.md) on the PostgreSQL version,
[ADR-0023](0023-catalog-in-foundationdb.md) on where the catalog is kept.

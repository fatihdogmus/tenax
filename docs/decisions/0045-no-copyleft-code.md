---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0116
---

# ADR-0045: Copy no AGPL, GPL or source-available code

## Context and problem

Tenax is released under the Apache License 2.0 ([ADR-0007](0007-apache-license.md)). Other projects solve problems that Tenax also has,
under licences of three kinds:

* **GPL** is a *copyleft* licence: a program that includes such code must be released under the same licence.
* **AGPL** is like the GPL, and it also applies when the program is only offered as a service over a network.
* **Source-available** means that everyone may read the code, but not use it freely.

May code from such projects be copied into Tenax?

## Considered options

* **Copy no code under these licences**

No other options were written down.

## Decision

We chose **to copy no AGPL, GPL or source-available code**. The reason was not written down at the time.

* **Reading such a project for ideas is allowed.** `pgfdb` and `pgrust`, both under the AGPL, are examples.
* **Running such a program as a separate program is allowed.** The benchmark tool `sysbench` is used this way. Its code and scripts never go
  into the repository.
* **Code ported from PostgreSQL is allowed**, under PostgreSQL's own licence. Every ported file keeps the PostgreSQL copyright header, and
  the `NOTICE` file at the top of the repository lists it.

The details are in [architecture.md](../architecture.md#databases-security-and-deployment) and [BENCHMARKS.md](../BENCHMARKS.md).

### Consequences

* Good, because projects under these licences can still teach us ideas and serve as separate tools.
* Bad, because their code cannot be reused, even where it solves the same problem.
* Bad, because a built-in version of an extension under the GPL or a source-available licence
  ([ADR-0059](0059-built-in-extensions.md)) has to be written from its documented behaviour.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`. The first plan banned AGPL code, and said the
same for GPL and source-available extensions. `AGENTS.md` now states one rule for all three kinds.

Related: [ADR-0062](0062-nothing-from-cockroachdb.md) and [ADR-0005](0005-code-from-cockroachdb.md) on CockroachDB, and
[ADR-0082](0082-citus-and-sqlsmith.md) on Citus and SQLsmith.

---
status: superseded by ADR-0005
date: 2026-12-24
decision-makers: owner
---

# ADR-0062: Never copy code from CockroachDB

## Context and problem

CockroachDB is a distributed SQL database that also speaks PostgreSQL's protocol. Tenax runs the kinds of benchmarks, or speed tests, that
CockroachDB publishes ([ADR-0060](0060-published-benchmarks.md)), and CockroachDB has code for them. Its licence is *source-available*:
everyone may read the code, but not use it freely. It is not open source. May we copy that code?

## Considered options

* **Copy nothing, and read it for ideas only**

No other options were written down.

## Decision

We chose **to copy nothing from CockroachDB**, because its licence is source-available, and Tenax takes no such code
([ADR-0045](0045-no-copyleft-code.md)). Reading it for ideas is allowed.

The same licence sets conditions on running CockroachDB and on publishing benchmarks of it. So Tenax is compared with the numbers that
CockroachDB publishes, unless the owner decides otherwise.

The benchmarks themselves are described in [BENCHMARKS.md](../BENCHMARKS.md).

### Consequences

* Good, because no licence has to be checked.
* Bad, because CockroachDB's benchmark code cannot be reused, and what we need from it has to be written by us.
* Bad, because we do not measure CockroachDB ourselves, unless the owner decides otherwise.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `b9a1be5`. The rule was written there for CockroachDB's
benchmark code, and it follows from [ADR-0045](0045-no-copyleft-code.md), which covers all source-available code.

It was replaced because the licence of one version, `v23.2.15`, had changed to the Apache License 2.0, which is open source. That version
may now be used. See [ADR-0005](0005-code-from-cockroachdb.md).

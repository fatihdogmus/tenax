---
status: rejected
date: 2026-12-24
decision-makers: owner
---

# ADR-0082: Copy tests from Citus and code from SQLsmith

## Context and problem

While the borrowed tests were planned ([ADR-0080](0080-borrowed-tests.md)), two more sources came up. Citus is a PostgreSQL extension, an
add-on to the server, that spreads tables over several machines. It is licensed under the AGPL-3.0. SQLsmith is a tool that generates random
SQL queries, licensed under the GPL-3.0. Should Tenax copy tests from Citus and code from SQLsmith?

## Considered options

* **Copy them**
* **Write our own**

## Decision

We turned this down, because [ADR-0045](0045-no-copyleft-code.md) forbids copying AGPL and GPL code. These are licences under which a
program that includes the code must be released under the same licence.

* CockroachDB's own query generator is out too: a comment in it says that it is based on SQLsmith.
* For random queries, Tenax plans its own generator, which compares the answers of Tenax with those of PostgreSQL.
* Two known ways of testing, *TLP* and *NoREC*, compare the results of different forms of one query. Tenax plans to use the idea in its own
  implementation.

The plan is in [testing.md](../testing.md#the-nine-layers) and in Milestone 5 of [PLAN.md](../PLAN.md).

### Consequences

* Good, because the licence rule holds without an exception.
* Bad, because the generator of random queries and the comparison of query variants have to be written by us.
* Bad, because the tests of Citus, which spreads tables over machines, cannot be reused.

## More information

Written down after the fact, in December 2026. This was considered while the borrowed tests were planned (commit `f4b4a8b`), but the
rejection was not in the documents until now.

Related: [ADR-0005](0005-code-from-cockroachdb.md) on what may be taken from CockroachDB.

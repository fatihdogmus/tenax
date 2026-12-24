---
status: superseded by ADR-0065
date: 2026-12-24
decision-makers: owner
---

# ADR-0017: Follow PostgreSQL 18 without naming the minor version

## Context and problem

Several parts of Tenax copy PostgreSQL's behaviour or are compared with it: the parser library `libpg_query`, the catalog files,
PostgreSQL's own tests, the `psql` client, the real PostgreSQL server that we compare against, and the version that Tenax reports to
clients. They must agree with each other. PostgreSQL 19 was already released, but `libpg_query` had no release for it. Which
PostgreSQL version does Tenax follow?

## Considered options

* **PostgreSQL 18**, with no minor version named
* **PostgreSQL 19**

## Decision

We chose **PostgreSQL 18**, the same in all of these places, and we stay on it through v1.0. The parser library was named as `libpg_query`
18.1.0. PostgreSQL 19 was not possible, because `libpg_query` had no release for it. The reason for leaving the minor version open was not
written down at the time.

The details are in [postgres-compatibility.md](../postgres-compatibility.md#versions).

### Consequences

* Good, because the parser, the catalog data, the tests and the server we compare against all follow one major version.
* Bad, because Tenax stays behind the newest PostgreSQL release through v1.0.
* Bad, because the minor version of each part was not fixed by this decision.

## Pros and cons of the options

### PostgreSQL 19

* Good, because it was the newer release.
* Bad, because `libpg_query` had no release for it.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Replaced by [ADR-0065](0065-postgresql-18-6.md). The prototype found that `libpg_query` 18.1.0 has the grammar of PostgreSQL 18.6,
so the other parts were set to 18.6 too.

Related: [ADR-0015](0015-postgresql-parser.md) on the parser, [ADR-0019](0019-exact-pins.md) on exact version pins.

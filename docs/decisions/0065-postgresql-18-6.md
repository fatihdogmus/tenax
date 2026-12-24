---
status: accepted
date: 2026-12-24
decision-makers: owner
supersedes: ADR-0017
---

# ADR-0065: Follow PostgreSQL 18.6, the version whose grammar our parser has

## Context and problem

Tenax followed "PostgreSQL 18" without a minor version ([ADR-0017](0017-any-postgresql-18.md)). The parser library, `libpg_query`
18.1.0, has the *grammar* of one exact release, PostgreSQL 18.6. The grammar is the set of rules that says which SQL text is valid.
Tenax compares itself with a real PostgreSQL server, so parser and server must agree on these rules. Which exact version do all the
other parts use?

## Considered options

* **PostgreSQL 18.6**, the version of the parser's grammar
* **Any PostgreSQL 18** ([ADR-0017](0017-any-postgresql-18.md)), the rule until then

## Decision

We chose **PostgreSQL 18.6**, because it is the version whose grammar `libpg_query` 18.1.0 carries.

* The same version is used for the catalog files, PostgreSQL's tests, the `psql` client, the server we compare against and the
  `server_version` that Tenax reports.
* We move to a newer 18 release only together with `libpg_query`.
* We stay on 18 through v1.0. PostgreSQL 19 is released, but `libpg_query` has no release for it yet.

The details are in [postgres-compatibility.md](../postgres-compatibility.md#versions).

### Consequences

* Good, because the parser and the server we compare against accept the same SQL.
* Bad, because a newer 18 release, with its fixes, cannot be taken until `libpg_query` has its grammar.
* Bad, because Tenax stays behind the newest PostgreSQL release through v1.0.

### Confirmation

[VERSIONS.md](../VERSIONS.md) lists every place where the version is pinned, with a checksum for the PostgreSQL source, the parser library
archive and each file of PostgreSQL's tests. Milestone 0 ends only when the test runner reports that all of PostgreSQL's tests pass
against the real PostgreSQL server.

## Pros and cons of the options

### Any PostgreSQL 18

* Bad, because it does not keep the server we compare against on the same release as the parser.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `4198176`.

Related: [ADR-0015](0015-postgresql-parser.md) on the parser, [ADR-0019](0019-exact-pins.md) on exact version pins,
[ADR-0047](0047-postgresql-as-oracle.md) on comparing with a real server. The finding about the grammar is in
[evidence/0002](evidence/0002-parser-linking.md).

---
status: rejected
date: 2026-12-24
decision-makers: owner
---

# ADR-0070: Bring all of arrays into Phase 1

## Context and problem

Arrays (values that hold a list of values) were planned for Phase 3. An audit found that the applications that Phase 1 has to
run, the JDBC driver (the Java library that connects to PostgreSQL) and `psql` already need some of them. PostgreSQL's test
files are sorted into tiers: Tier A must pass in Phase 1, and a file that needs arrays is in the later Tier B. How much of
arrays moves into Phase 1?

## Considered options

* **Bring all of arrays into Phase 1**
* **Bring only a small part of arrays into Phase 1** ([ADR-0069](0069-part-of-arrays.md))
* **Drop Keycloak, one of the two applications, from the proof of Phase 1** ([ADR-0072](0072-drop-keycloak.md))

## Decision

We turned this down. The reason was not written down at the time.

What was written down is what it would have changed: moving all of arrays would have made 4 more test files Tier A: `text`,
`regex`, `prepare` and `sanity_check`. We chose [the small part](0069-part-of-arrays.md) instead.

### Consequences

* Good, because Phase 1 builds only the small part of arrays, and the rest stays in Phase 3.
* Bad, because those 4 files stay in Tier B, so Phase 1 does not require them to pass as whole files.

The statements in `text` and `prepare` that need only Tier A still count, through the second gate for single statements
([ADR-0068](0068-core-statements.md)).

## More information

Written down after the fact, in December 2026. The decision first appears in commit `9e86929`.

The counts for these files are in the [audit of the tests](../audit/tier-a-dependencies.md). The needs of the applications
are in the [audit of the application SQL](../audit/application-sql.md).

Related: [ADR-0050](0050-three-tiers.md) on the three tiers.

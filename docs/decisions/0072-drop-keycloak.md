---
status: rejected
date: 2026-12-24
decision-makers: owner
---

# ADR-0072: Drop Keycloak from the proof of Phase 1

## Context and problem

Phase 1, the first usable version, is proven by running two applications without changes, Gitea and Keycloak
([ADR-0057](0057-gitea-and-keycloak.md)). An audit of their SQL found that Keycloak did not fit the plan. It needs arrays
(values that hold a list of values), which were planned for Phase 3. It sends `SKIP LOCKED`, which asks to leave out locked
rows and which Tenax was to answer with an error. Its first start keeps a transaction open for longer than Tenax allows.
Should Phase 1 be proven without Keycloak?

## Considered options

* **Drop Keycloak from Milestone 7**
* **Bring a small part of arrays into Phase 1** ([ADR-0069](0069-part-of-arrays.md))
* **Bring all of arrays into Phase 1** ([ADR-0070](0070-all-arrays.md))

## Decision

We turned this down, because it would not have helped with arrays. The metadata calls of the JDBC driver (the Java library
that connects to PostgreSQL) and the `\d` command of `psql`, which describes a table, use arrays too. Both would still fail
without Keycloak.

### Consequences

* Good, because Phase 1 is still proven with both applications.
* Bad, because Phase 1 has to meet Keycloak's needs: [a small part of arrays](0069-part-of-arrays.md),
  [an opt-in for `SKIP LOCKED`](0076-skip-locked-opt-in.md) and
  [an extra step to install its tables](0071-keycloak-sql-export.md).

### Confirmation

Milestone 7 ends only when both applications, unmodified, pass their smoke tests, which are short checks that the main
functions work.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `9e86929`.

The full findings are in the [audit of the application SQL](../audit/application-sql.md). If Keycloak's own SQL export turns
out not to be enough, another application is one of the choices ([ADR-0071](0071-keycloak-sql-export.md)).

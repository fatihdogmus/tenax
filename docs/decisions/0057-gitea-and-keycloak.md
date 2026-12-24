---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0112
---

# ADR-0057: Prove Phase 1 with Gitea and Keycloak, unmodified

## Context and problem

Phase 1 is the first usable version of Tenax. Its plan ends with Milestone 7, which tries real applications and benchmarks. Applications are
meant to connect to Tenax as if it were PostgreSQL. Which real applications should show this?

## Considered options

* **Gitea and Keycloak.** Gitea is a server for Git repositories, written in Go. Keycloak is a server for logins and user accounts, written
  in Java.

No other options were written down.

## Decision

We chose **Gitea and Keycloak, both unmodified**. One is written in Go and the other in Java, which gives two different database drivers
(the libraries through which a program talks to a database) and two styles of SQL.

Each one is deployed and runs an end-to-end smoke test, a short run through its main functions. The details are in
[PLAN.md](../PLAN.md), Milestone 7.

### Consequences

* Good, because the proof covers two languages, two drivers and two styles of SQL.
* Good, because their statements could be recorded and checked long before Tenax can run the applications
  ([audit](../audit/application-sql.md)).
* Bad, because neither application may be changed to fit Tenax. What they send, Tenax has to answer. The audit found that this needs a part
  of arrays in Phase 1.
* Bad, because Keycloak's normal first start keeps a transaction open longer than FoundationDB, the database under Tenax, allows. Its tables
  have to be installed in another way.

### Confirmation

Milestone 7 ends only when both unmodified applications pass their smoke tests. From Milestone 5 on, their recorded statements are replayed
against Tenax and PostgreSQL, and the scoreboard of test results shows the rate for each application.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

What was found about the two applications later:

* [ADR-0069](0069-part-of-arrays.md): a small part of arrays and `row_number()` moves into Phase 1.
* [ADR-0071](0071-keycloak-sql-export.md): Keycloak's tables are installed from its own SQL export.
* [ADR-0076](0076-skip-locked-opt-in.md): a setting allows `SKIP LOCKED`, which Keycloak uses to leave out rows that others have locked.
* [ADR-0072](0072-drop-keycloak.md): dropping Keycloak from the proof was turned down.

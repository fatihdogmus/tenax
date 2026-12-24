---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0071: Install Keycloak's tables from its own SQL export

## Context and problem

Keycloak is one of the two applications that Phase 1 has to run without changes ([ADR-0057](0057-gitea-and-keycloak.md)). At
its first start it creates its tables. It protects this with a lock: one connection keeps a transaction open while another
connection creates the tables. On PostgreSQL 18 this transaction took 10.9 seconds. Tenax ends a transaction after about 5
seconds ([ADR-0025](0025-one-foundationdb-transaction.md)), so the first start would fail. How are Keycloak's tables
installed?

## Considered options

* **Install the tables with Keycloak's own SQL export**

No other options were written down.

## Decision

We chose **Keycloak's own SQL export**, because Keycloak documents a mode for this. With the setting
`migration-strategy=manual`, Keycloak writes the SQL into a file instead of running it, and `psql` then runs the file.
Milestone 7 is planned to install Keycloak that way.

**This is not tested yet.** The plan says to try it early. The details are in the
[audit of the application SQL](../audit/application-sql.md).

### Consequences

* Good, because Keycloak itself stays unchanged.
* Good, because, if the export works, the 5-second limit does not have to be lifted for Phase 1.
* Bad, because Keycloak's normal first start fails on Tenax. Users have to take the extra step, and it is listed as a known
  limit.
* Bad, because the decision rests on a mode that has not been tried yet.
* Bad, because a second long transaction took 3.1 seconds, which leaves little room on a slower system.

### Confirmation

Milestone 7 installs Keycloak this way and ends only when both applications, unmodified, pass their smoke tests, which are
short checks that the main functions work.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `9e86929`.

The times were measured with one user on an idle machine. Milestone 7 measures them properly.

If the export is not enough, the choice is between long transactions, which are planned for after v1.0
([ADR-0058](0058-long-transactions-later.md)), and another application.

Related: [ADR-0072](0072-drop-keycloak.md) on dropping Keycloak.

---
status: accepted
date: 2026-12-24
decision-makers: owner
supersedes: ADR-0017
---

# ADR-0046: `SKIP LOCKED` is an error unless a setting turns it into a plain lock

## Context and problem

`SELECT ... FOR UPDATE SKIP LOCKED` leaves out rows that another transaction has locked. The rule until then was to refuse it
([ADR-0017](0017-refuse-skip-locked.md)). Keycloak, which must run unmodified ([Gitea and Keycloak](../choices.md#gitea-and-keycloak)), sends it
in normal work: to refresh a login session and to delete old events. With the error, updating a session would fail. What should
Tenax do?

## Considered options

* **Keep the error as the default, and add a setting that allows the clause**
* **Always refuse the clause** ([ADR-0017](0017-refuse-skip-locked.md))
* **Turn off Keycloak's persistent sessions**

## Decision

We chose **an error by default and an opt-in setting**, because Keycloak can then run unmodified, and nobody else gets the weaker
behaviour without asking. Keycloak can turn the setting on in its connection URL.

`SET tenax.skip_locked = for_update` treats the clause like a plain `FOR UPDATE` ([ADR-0016](0016-row-locks-conflict.md)).
**It does not skip anything.** Workers that ask for the next job at the same time get the same one, and all but one fail with
`40001`, a conflict, at `COMMIT`. The user documentation must say so.

`NOWAIT` stays an error, and no setting allows it.

The details are in [transactions.md](../transactions.md#row-locks).

### Consequences

* Good, because the data stays right: two workers cannot both commit the same job.
* Bad, because more workers do not make a queue faster.
* Bad, because work outside the database, such as sending an e-mail, may be done twice before one worker fails.
* Bad, because a program that turns the setting on must handle `40001` where PostgreSQL would have given it another row.

### Confirmation

Milestone 3 ends only when the clause is an error by default, and when, with the setting, workers that take jobs from one queue
under faults never both commit the same job, every job is done in the end, and workers that took different jobs both commit.

## Pros and cons of the options

### Always refuse the clause

* Good, because no program can get the weaker behaviour.
* Bad, because updating a login session in Keycloak would fail.

### Turn off Keycloak's persistent sessions

* Bad, because it may avoid the clause for sessions, but not for deleting old events. This was not tried.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f4b4a8b`. The uses in Keycloak are listed in
the [audit of application SQL](../audit/application-sql.md).

Real skipping belongs to the lock waiting planned for after v1.0 ([ADR-0040](0040-long-transactions-later.md)).

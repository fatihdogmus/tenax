---
status: accepted
date: 2026-12-25
decision-makers: owner
amends: ADR-0057 (which applications Phase 1 must run), ADR-0069 (which array functions Phase 1 has)
---

# ADR-0112: Test against seven more real applications, three of them in Phase 1

## Context and problem

[ADR-0057](0057-gitea-and-keycloak.md) proves Phase 1 with Gitea and Keycloak. Two applications show little of what programs really send to
PostgreSQL: no Ruby, no PHP, no Python, and few transactions at the same time. We read about 50 open source applications and recorded twelve
([evidence](evidence/0112-applications.md)). Which of them must run on Tenax, and when?

## Decision drivers

* Each one adds something: a language, a framework, a kind of load.
* It has tests of its own, so that "it runs" is more than an impression.
* It needs little that Tenax does not have by then.

## Considered options

* **Seven more, each in the milestone that first has what it needs**
* **Gitea and Keycloak only**
* **All twelve**

## Decision

We chose **seven more, in steps**.

| Milestone | Application | What it adds |
|---|---|---|
| 7 | Temporal, its core database (Go) | Many transactions at once. Its search database stays on PostgreSQL until Milestone 12 |
| 7 | Redmine (Ruby on Rails) | The widest range of queries, 5,871 tests |
| 7 | Nextcloud (PHP) | 6,388 database tests |
| 11 | Healthchecks (Python with Django) | 1,796 tests in two minutes. Needs the type `inet` |
| 11 | Fineract (Java) | A bank: `numeric`, many schema changes. Its installation needs JSON functions and `uuid-ossp` |
| 12 | Umami (TypeScript with Prisma) | Statistics queries, tests over HTTP |
| 12 | Synapse (Python) | The largest load, and it repeats after `40001` |

For Redmine and Nextcloud, three small things move into Milestone 5: `COMMENT`, `DISCARD ALL`, and the array functions `array_agg`, `array_position` and
`generate_subscripts`. They still count as Tier B, as the other arrays do.

### Consequences

* Good, because Phase 1 is then tried with Go, Java, Ruby and PHP, and v1.0 with Python and TypeScript as well.
* Good, because applications with large test suites of their own find mistakes that a short tour does not.
* Bad, because Phase 1 grows.
* Bad, because Temporal expects row locks that wait. It may be slow on Tenax.
* Bad, because Nextcloud needs `tenax.skip_locked` for two queries, and a database user that may not create roles.

### Confirmation

The milestone named above ends only when the application runs unmodified and its tests give the same result as on PostgreSQL 18. A test that also fails there
does not count.

## Pros and cons of the options

### Gitea and Keycloak only

* Good, because Phase 1 stays smaller.
* Bad, because the plan would not have noticed that it lacks [deferrable foreign keys](0113-deferrable-foreign-keys.md), which every Django application needs.

### All twelve

* Bad, because the other five add little. Vikunja uses the same database library as Gitea. River and Lemmy need features planned for after v1.0. Unleash
  and Miniflux are good substitutes if one of the seven fails for reasons of its own.

## More information

Extensions are planned for [after v1.0](0059-built-in-extensions.md), so the owner still has to decide on `uuid-ossp` before Milestone 11, and on
`pgcrypto`, which Umami only creates and does not use, before Milestone 12.

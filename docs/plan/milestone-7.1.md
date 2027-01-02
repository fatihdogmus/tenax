# Milestone 7.1: ORMs, Gitea & Keycloak

[Back to Milestone 7](milestone-7.md)

* Run the PostgreSQL backend test suites of Django and SQLAlchemy; triage every failure into `missing-tier-b-feature`, `optimistic-retry-app-assumption`, or `bug`.
* Deploy **Gitea** (Go) and **Keycloak** (Java), unmodified, and run their own integration and end-to-end tests on PostgreSQL and on Tenax. Leave out what also fails on PostgreSQL. Neither application [repeats a transaction after `40001`](../audit/application-sql.md#other-things-to-know), so these tests also show where that hurts.
* Run smoke flows of our own through both, also of what the audit [did not exercise](../audit/application-sql.md#how-it-was-done).
* Let Keycloak create its tables in its [normal first start](../choices.md#the-first-start-of-keycloak). Keycloak also needs `tenax.skip_locked` in its connection URL.
* Restore a plain-format `pg_dump` of a Tier A schema from vanilla PostgreSQL 18 into Tenax (with chunked `COPY` enabled) and compare the contents.

## Exit criteria

* [ ] ORM suite pass rates and triage reports are committed to the scoreboard. No failure is left in the class `bug`.
* [ ] The integration and end-to-end tests of Gitea and Keycloak give the same results as on PostgreSQL 18. Each difference is explained, and the owner accepts it.
* [ ] Gitea and Keycloak, both unmodified, pass our smoke flows, also with three Tenax servers behind HAProxy of which one is stopped meanwhile.
* [ ] The `pg_dump` restore matches the source.

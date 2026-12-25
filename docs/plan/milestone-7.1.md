# Milestone 7.1: ORMs, Gitea & Keycloak

[Back to Milestone 7](milestone-7.md)

* Run the PostgreSQL backend test suites of Django and SQLAlchemy; triage every failure into `missing-tier-b-feature`, `optimistic-retry-app-assumption`, or `bug`.
* Deploy **Gitea** (Go) and **Keycloak** (Java), unmodified, and run end-to-end smoke suites, also of what the audit [did not exercise](../audit/application-sql.md#how-it-was-done).
* Install Keycloak's tables with its own SQL export (`migration-strategy=manual`), because its normal first start keeps a transaction open for about 11 seconds ([audit](../audit/application-sql.md#3-the-first-start-of-keycloak)). Try the export **first**: it is untested, and if it fails, the owner must choose another way. Keycloak also needs `tenax.skip_locked` in its connection URL.
* Restore a plain-format `pg_dump` of a Tier A schema from vanilla PostgreSQL 18 into Tenax (with chunked `COPY` enabled) and compare the contents.

## Exit criteria

* [ ] ORM suite pass rates and triage reports are committed to the scoreboard. No failure is left in the class `bug`.
* [ ] Gitea and Keycloak, both unmodified, pass smoke flows, also with three Tenax servers behind HAProxy of which one is stopped meanwhile.
* [ ] The `pg_dump` restore matches the source.

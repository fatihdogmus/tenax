# What twelve applications send to PostgreSQL

The measurements behind [seven more applications](../choices.md#seven-more-applications), [deferrable foreign keys](../choices.md#deferrable-foreign-keys-in-phase-1),
[stored JSON](../choices.md#stored-json-in-phase-1) and [ADR-0074](../decisions/0074-advisory-locks-lock.md) on advisory locks. Measured on 24 December 2026.

About 50 open source applications were read. Twelve of them ran against vanilla PostgreSQL 18.6 with every statement logged, mostly with their own
test suites. `testkit audit-log` then sorted the statements by the feature they need, as in the
[audit of Gitea and Keycloak](application-sql.md).

* 11.2 million statements, which come down to 21,594 different ones when literals, list lengths and generated names are removed.
* 15,982 of them are queries, which here means everything except schema changes.
* **Nothing ran against Tenax.** "Works" means that the audit finds no missing feature, in the statement or in a table it uses.
  Redmine and Nextcloud were started on Tenax later ([what they still miss](#what-redmine-and-nextcloud-still-miss-on-tenax)).
* The numbers say what test suites send, not what users do.

## Which queries work

"Phase 1" is Tier A with the arrays and `row_number()` of [a small part of arrays](../choices.md#a-small-part-of-arrays). "Three features" adds stored JSON, `COMMENT` and
deferrable constraints. The search database of Temporal is a separate database, so there are 13.

| Application | Version | Licence | Different queries | Phase 1 | With the three features |
|---|---|---|---|---|---|
| Temporal, core | 1.33.0 | MIT | 92 | 100% | 100% |
| Fineract | 1.16.1 | Apache 2.0 | 1,682 | 99.8% | 99.9% |
| Redmine | 7.0.4 | GPL 2 | 3,658 | 99.8% | 99.8% |
| Vikunja | 2.9.1 | AGPL 3 | 3,126 | 90.4% | 98.5% |
| Nextcloud | 35.0.4 | AGPL 3 | 1,409 | 88.7% | 99.9% |
| Synapse | 1.167.1 | AGPL 3 or commercial | 2,480 | 87.3% | 91.9% |
| Umami | 3.5.1 | MIT | 594 | 70.2% | 94.3% |
| Miniflux | 2.3.7 | Apache 2.0 | 486 | 56.8% | 56.8% |
| Unleash | 8.4.0 | AGPL 3 | 1,246 | 45.3% | 76.3% |
| Temporal, search | 1.33.0 | MIT | 8 | 37.5% | 37.5% |
| River | 0.51.3 | MPL 2.0 | 360 | 27.2% | 31.1% |
| Lemmy | 0.19.22 | AGPL 3 | 341 | 25.8% | 25.8% |
| Healthchecks | 5.1 | BSD 3-Clause | 500 | 10.2% | 85.2% |
| **All** | | | 15,982 | **82.3%** | **91.4%** |

River's number is too low: one migration creates a trigger that a later one drops, and the audit does not take that back. Without it, 57% work.

## What blocks the rest

| Feature | Databases | Queries blocked | Schema statements |
|---|---|---|---|
| JSON and JSONB | 10 | 1,485, of which 1,314 only store or read the value | 573 |
| Arrays beyond Milestone 5 | 8 | 150 | 25 |
| Triggers | 3 that need them, 3 more in tests or old migrations | 588 | 277 |
| SQL functions | 5 | 190 | 273 |
| PL/pgSQL | 5 | 8 | 184 |
| `COMMENT` | 5 | 0 | 38 |
| Extensions | 5 | 0 | 8 |
| Advisory locks | 5 | 9 | 0 |
| Enums | 4 | 195 | 126 |
| Window functions beyond `row_number()` | 3 | 151 | 0 |
| Full-text search | 3 | 139 | 115 |
| Network address types | 3 | 70 | 28 |
| `SKIP LOCKED` | 3 | 31 | 0 |
| Deferrable constraints | 2 | 462 | 307 |

* The split between "only stores JSON" and "computes with JSON" was made with a pattern. A check by hand found about 6 of 1,314 on the wrong side.
* **Django** makes every foreign key `DEFERRABLE INITIALLY DEFERRED`, so hardly any table of Healthchecks can exist without them.
* **Redmine** sends five catalog queries at its first start that use `array_agg`, `array_position` or `generate_subscripts`. Every Rails application sends
  them. Between tests it sends `DISCARD ALL`.
* **Fineract** needs `json_build_array`, `json_build_object`, `json_array_elements` and `json_typeof` in two statements of its installation, and
  `uuid_generate_v4()` from the extension `uuid-ossp` in another.
* **Temporal's search database** needs `DO` blocks and a function in PL/pgSQL ([12.1](../plan/milestone-12.1.md)), reading parts of `jsonb`
  ([11.2](../plan/milestone-11.2.md)), stored generated columns ([12.2](../plan/milestone-12.2.md)), and `tsvector` and GIN indexes
  ([11.3](../plan/milestone-11.3.md)). Its GIN indexes begin with a `char` column, which needs the extension `btree_gin`. It is the
  only extension that comes [before v1.0](../choices.md#btree_gin-before-the-other-extensions), also in 11.3, because
  [12.4](../plan/milestone-12.4.md) ends with this database working.
* **Advisory locks:** Redmine, Umami and Unleash send them at their first start, River and Vikunja only in tests. By their source, at least 12 of the
  applications that were only read use them too, mostly so that two servers do not change the schema at once.
* `NOWAIT` was never sent.

## Transactions

* Of over 1 million transactions, 5 lasted more than five seconds: four in Redmine and one in Unleash, all because of how a test is written.
* Five wrote more than 10 MB, in tests of River and Unleash.
* The longest transaction of a first start took 4.7 seconds, in Fineract. Keycloak, with 10.9 seconds, stays the exception.
* Synapse repeats a transaction up to five times after `40001`. Most others do not. Temporal expects row locks that wait, and treats `40001` as "outcome
  unknown": it loads the affected data again.

## What Redmine and Nextcloud still miss on Tenax

Both were started on Tenax itself: Redmine 7.0.4 stops in its migrations, while Nextcloud 35.0.4 installs and runs as a superuser.

| Missing feature | Who needs it | Milestone |
|---|---|---|
| Comparing and sorting arrays, such as `DISTINCT` over `text[]` | Redmine, which stops in its migrations | [11.1](../plan/milestone-11.1.md) |
| The domains of `information_schema` in `pg_type` | Redmine, which lists the types but finds the rows missing | [11.1](../plan/milestone-11.1.md) |
| The `plpgsql` row in `pg_extension` | Redmine | [12.1](../plan/milestone-12.1.md) |
| `pg_available_extensions` | Redmine | [After v1.0](../future/extensions.md) |
| `GRANT` and `REVOKE` on a database, and an owner for a database or schema | Nextcloud, which goes on without the first and needs the second to run as an ordinary user | [13.1](../plan/milestone-13.1.md) |

Neither was seen to open a connection to another computer.

## What was not covered

* Synapse, Lemmy and Fineract ran only a part of their tests.
* No recording covers .NET or Elixir.
* The recordings hold no parameter values and no results. They are good for counting, not for replaying, and are not kept in this repository.

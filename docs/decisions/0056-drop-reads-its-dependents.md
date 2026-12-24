---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0024 (what a schema change conflicts with)
---

# ADR-0056: `DROP` checks its dependents in the database, not in its cache

## Context and problem

`DROP TABLE t` must fail if a view uses `t`. Under [ADR-0024](0024-schema-changes-abort-only-users.md), a schema change writes the schema keys
of everything it creates, changes or drops. `CREATE VIEW v AS SELECT * FROM t` creates `v` and does not change `t`, so it writes nothing about
`t`. Now both run at the same time. The view commits first. The `DROP`, whose view of the data is older, found no dependents and commits
second. FoundationDB sees no conflict, and `v` points to a table that no longer exists. How do two schema changes notice that one builds on
what the other removes?

## Considered options

* **`DROP` reads the list of dependents from the database, with a conflict range**
* **Everything that starts to depend on an object writes that object's schema key**
* **Schema changes run one after another in each database**

## Decision

We chose that **`DROP` reads the list of dependents**, because the cost falls on the rare statement, and running transactions are not
disturbed.

The list is `pg_depend`, which exists anyway. `DROP`, and every `ALTER` that is refused because of dependents, reads the entries about its
object from FoundationDB with a conflict range. A new dependent that commits first adds an entry to that range, so the `DROP` fails with
`40001`, or is repeated where [automatic retry](0045-retry-only-whole-transactions.md) allows it. The opposite order is already covered: the
view records `t` as used, and conflicts if `t` was dropped first. This is part of the catalog in Milestone 2. The rule is in
[catalog.md](../catalog.md#which-transactions-a-schema-change-aborts).

### Consequences

* Good, because `CREATE VIEW` or a new foreign key does not abort transactions that write to the table.
* Good, because no new key is needed.
* Bad, because every kind of dependency must be written to `pg_depend`, also those that PostgreSQL handles by locks alone.
* Bad, because dropping a schema or using `CASCADE` reads many entries.

### Confirmation

A simulation runs random schema changes that depend on each other at the same time. Afterwards every entry in the catalog must point to an
object that exists. The check must fail when `DROP` reads from the cache.

## Pros and cons of the options

### Everything that depends writes the object's schema key

* Good, because one rule covers both orders.
* Bad, because creating a view on a busy table would abort every transaction that is writing to it.

### Schema changes run one after another

* Good, because it is the simplest to reason about.
* Bad, because PostgreSQL's parallel regression tests change the schema all the time, and most of these changes would conflict for no reason.

## More information

* A study of 207 bugs in schema changes found that about 93% need several statements on the same object:
  [DDLumos, ATC 2025](https://www.usenix.org/system/files/atc25-wu-zhiyong.pdf), section 4.3. It covers PostgreSQL, MySQL and MariaDB.
* The gap was found by reasoning. No source describes it, and no engine existed yet to show it.

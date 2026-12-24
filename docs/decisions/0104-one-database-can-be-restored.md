---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0042 (what lies under a database's prefix)
---

# ADR-0104: The key layout allows one database to be restored alone

## Context and problem

One FoundationDB cluster holds many Tenax databases, each under its own key prefix ([ADR-0042](0042-databases-by-key-prefix.md)). Sooner or later
somebody will want yesterday's state of *one* of them back, while the others go on. FoundationDB's restore command locks the whole cluster, so
this has to be done by restoring elsewhere and copying the keys of that database. That works only if its keys are complete and still make sense when
they come back. Backup is built in Milestone 14, but the keys are fixed in Milestone 2. What must hold from the start?

## Decision drivers

* Moving keys later is expensive, while adding a key is cheap.
* Nothing is built now that only a restore needs.

## Considered options

* **Three rules for the layout now, and the restore itself later**
* **Decide everything in Milestone 14**
* **One cluster per database** for users who need this

## Decision

We chose **three rules for the layout now**, because they cost almost nothing today:

1. **Everything that belongs to a database lies under its prefix.** ADR-0042 already says so, but the jobs of online schema changes were planned outside.
   They move inside.
2. **The number of a database is never used again,** also not after `DROP DATABASE`.
3. **No value under the prefix repeats that number.** So the keys can come back under another prefix, next to the original.

What belongs to the whole cluster has its own place: the list of databases, the roles, and the counter for new numbers. The layout is in
[storage.md](../storage.md#key-layout).

### Consequences

* Good, because one database can be copied, moved to another cluster or brought back, with one range of keys.
* Good, because old data can never appear in a new database that happens to get the same number.
* Bad, because a server that looks for unfinished schema jobs must look under every database instead of in one place.
* Bad, because this alone does not make a restore safe. Servers keep blocks of sequence numbers and a copy of the catalog in memory, and both would be
  wrong afterwards. Milestone 14 needs a number per database that rises with every restore and makes servers forget both.
* Bad, because the rules were found by reading. Nobody has tried such a restore.

### Confirmation

* Milestone 2: a test copies all keys under one prefix to another prefix, registers it as a database, and gets the same answers from both.
* The test fails when a key or a value holds the old number. It runs again whenever a new kind of key is added.

## Pros and cons of the options

### Decide everything in Milestone 14

* Good, because the needs are clearer then.
* Bad, because every stored database would have to be rewritten if a key is in the wrong place.

### One cluster per database

* Good, because FoundationDB's own tools then do everything.
* Bad, because each cluster needs its own machines and care. ADR-0042 chose otherwise.

## More information

* `fdbrestore start` locks the cluster and makes all running transactions fail: FoundationDB 8.0.1, `fdbbackup/backup.cpp`, lines 2338 to 2339, and
  `fdbclient/ManagementAPI.cpp`, lines 2342 to 2360. A key prefix can be chosen, but the lock stays.
* 775 customers of Atlassian lost access in 2022, after their sites were deleted by mistake. Bringing them back took up to 14 days
  ([post-incident review](https://www.atlassian.com/blog/how-we-build/post-incident-review-april-2022-outage)).
* PostgreSQL also restores single databases only from a logical copy made by `pg_dump`. Tenax will have that way in any case.
* Look again in Milestone 14, or when a first restore has been tried.

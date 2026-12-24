---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0034 (no full reload in Phase 1)
---

# ADR-0090: After a schema change, a server reloads only the objects that changed

## Context and problem

One key in FoundationDB, `metadataVersion`, tells every server that some schema change has happened somewhere. In Phase 1,
[ADR-0034](0034-catalog-in-foundationdb.md) then loaded the whole catalog again. PostgreSQL's catalog alone has thousands of rows, and the
regression suite changes the schema all the time, in parallel. Each change would make every server load everything while its statements wait.
If loading ever takes longer than the time between two changes, or than FoundationDB's five seconds, it never finishes. What does a server
load after a change?

## Decision drivers

* The cost follows the size of the change, not the size of the catalog.
* No new structure if an existing one is enough.
* The stored layout must allow it from the first catalog on, because changing it later means converting data.

## Considered options

* **Compare the schema keys and load only what differs**
* **Load everything** in Phase 1, and improve it in Milestone 9
* **A log of changes** that servers read from where they left off

## Decision

We chose to **compare the schema keys**, because what is needed is already stored: each object has a
[schema key](0035-schema-changes-abort-only-users.md) that holds the version of its last change.

When `metadataVersion` has moved, the server reads the range of all schema keys of its database, compares the versions with those in its
cache, and loads only the objects that differ. It reads the range without a conflict range. Otherwise every schema change would abort every
transaction that had to reload. One reload runs at a time, and all waiting statements share it. This is built in Milestone 2. The details are in
[catalog.md](../catalog.md#the-catalog-and-its-cache).

### Consequences

* Good, because after one change a server reads one short range and one object.
* Good, because only plans that use a changed object are bound again.
* Bad, because the full load at the start of a server remains as a second way to fill the cache.
* Bad, because the range still grows with the number of objects. With 10,000 tables and their indexes this may miss Milestone 9's goal of
  under 1 ms. Then the log of changes is the next step.
* Bad, because the keys of dropped objects stay behind and make the range longer, until something removes them.
* Bad, because every schema change must write the schema key of every object whose cached form it changes, also of indirectly changed ones.

### Confirmation

* After every schema change in the simulation, the updated cache is compared with a freshly loaded one. They must be equal.
* A test counts the keys read per reload. It fails if one `CREATE TABLE` causes more reads than the range of schema keys and the new table's own
  rows.

## Pros and cons of the options

### Load everything

* Good, because it is the least code and cannot forget anything.
* Bad, because it slows down the regression suite from Milestone 3 on, and is a loop that can keep a busy server broken.
* Bad, because it is replaced later anyway.

### A log of changes

* Good, because its cost depends only on the number of changes.
* Bad, because it is a new structure that must be trimmed, and a server that was away too long needs the full load anyway.

## More information

* FoundationDB's [design note on `metadataVersion`](https://raw.githubusercontent.com/apple/foundationdb/8.0.1/design/metadata-version.md) describes
  the key for data that rarely changes.
* The Record Layer warns that a cache based only on this key becomes much less useful when many users change it:
  [release notes 2.8](https://foundationdb.github.io/fdb-record-layer/ReleaseNotes.html).
* Empty caches as a danger after a restart: [Amazon DynamoDB, ATC 2022](https://www.usenix.org/system/files/atc22-elhemali.pdf), section 6.6.
* Look again when Milestone 9 measures a catalog with 10,000 tables.

---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0093
---

# ADR-0078: Give every stored format a version

## Context and problem

A *stored format* is the way data is laid out in FoundationDB, for example the bytes of a row or a key. During an upgrade, old and
new servers share one database. If a new server writes something that an old one reads wrongly, data is lost. How can the format
change without that risk?

## Considered options

* **A version on every stored format, and one format version for the whole cluster**

No other options were written down.

## Decision

We chose **a version on every stored format**, because a server must never misread what another server wrote.

* Rows, keys, markers (records that show whether a commit happened), sequences and schema jobs (long-running schema changes) are all
  versioned. A server that meets a version it does not know stops with an error and never guesses.
* The cluster has one format version. A new server keeps writing the old format until every server is upgraded and the version is raised.
  Raising it also aborts the writes of servers that have not noticed yet.
* The repository keeps example bytes of every format, and a test reads them.
* Until the first release, the owner may decide to throw old data away instead.

The details are in [storage.md](../storage.md#changing-a-stored-format).

### Consequences

* Good, because an old server fails with an error instead of damaging data.
* Good, because the example bytes catch a change that alters writing and reading together, which a test that only writes and reads
  back cannot see.
* Good, because checking the cluster's version costs no extra read.
* Bad, because a new server has to be able to write the old format too, until the version is raised.
* Bad, because a format change takes two steps: upgrade all servers, then raise the version.
* Bad, because writes fail on a server that has not yet noticed that the version was raised.

### Confirmation

Milestone 2 ends only when a server refuses a format it does not know, and raising the cluster's version aborts the writes of a server
that has not noticed. Milestone 14 ends only when the previous and the new release run together on one database under load and faults,
through an upgrade and back again, with no damaged data and no lost commit.

## More information

This came out of a study of how YugabyteDB, another distributed PostgreSQL-compatible database, handles upgrades.

Written down after the fact, in December 2026. The decision first appears in commit `f4b4a8b`.

Related: [ADR-0022](0022-key-encoding.md) on keys, [ADR-0023](0023-row-encoding.md) on rows.

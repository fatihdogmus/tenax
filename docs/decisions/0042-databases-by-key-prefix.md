---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0104
---

# ADR-0042: Keep many databases in one cluster, separated by a key prefix

## Context and problem

Tenax keeps its data in FoundationDB, which stores keys and values in one sorted order. Users of an SQL server can create several databases,
each with its own tables. How are these databases kept apart, and what protects them?

## Considered options

* **One cluster for all databases, separated by a key prefix**

No other options were written down.

## Decision

We chose **to keep many SQL databases in one FoundationDB cluster, each under its own key prefix**. The reason was not written
down at the time.

* Every key that belongs to a database starts with that database's *object identifier* (OID), the number that names it in the
  catalog. Data for the whole cluster is kept outside these prefixes.
* `DROP DATABASE` clears the *range*: one operation that removes all keys with this prefix.
* **FoundationDB is not a security boundary.** Whoever can reach the cluster can read and write every database. It must be on a
  private network, and the deployment guides must say so.

The details are in [architecture.md](../architecture.md#databases-security-and-deployment) and [storage.md](../storage.md#key-layout).

### Consequences

* Good, because dropping a database is one clear of a key range.
* Bad, because the databases are only kept apart by Tenax. Anyone with access to the cluster can get around it.
* Bad, because safety depends on how the network is set up, which Tenax does not control.

### Confirmation

One exit criterion of Milestone 5 covers a part of the separation: two databases never share cached sequence numbers.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0009](0009-all-data-in-foundationdb.md) on keeping all data in FoundationDB, and [ADR-0043](0043-blood-tls.md) on
the security of client connections.

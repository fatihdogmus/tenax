---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0009: Keep all data in FoundationDB and none in the SQL nodes

## Context and problem

Applications should connect to Tenax as if it were PostgreSQL, but Tenax should not depend on a single machine. FoundationDB is a
distributed store of keys and values with transactions. Where does the data live, and which parts does Tenax build itself?

## Decision drivers

* Losing a machine must not stop the database.
* Users should not have to choose *shard keys*, the columns that say on which machine a row goes.

## Considered options

* **FoundationDB below, stateless SQL nodes above**
* **Rewrite FoundationDB's server in Blood** as well, called "Scope 3" in the first plan

## Decision

We chose **FoundationDB below and stateless SQL nodes above**, because FoundationDB keeps copies of the data, lets another machine take over
when one fails, splits the data over machines and rebalances it while running. Tenax provides SQL on top of it.

* A SQL node is *stateless*: it holds no durable data. All nodes are identical, and a client can connect to any of them.
* FoundationDB's server itself is never rewritten. The reason was not written down at the time.

The details are in [architecture.md](../architecture.md#packages) and [foundationdb.md](../foundationdb.md#limits).

### Consequences

* Good, because losing a SQL node drops only its own client connections.
* Good, because FoundationDB gives *strict serializability*: transactions behave as if they ran one at a time, in an order that agrees with
  real time.
* Bad, because a FoundationDB transaction lasts about 5 seconds and writes at most 10 MB.
* Bad, because the storage computes nothing. All filtering and adding up happens in the SQL nodes, so a scan of a large table moves every
  row over the network.
* Bad, because FoundationDB does not wait on row locks. One of two conflicting transactions fails at commit, with the PostgreSQL error
  `40001`, and the application has to run it again.
* Bad, because FoundationDB is not a security boundary: anyone who can reach the cluster can read and write every database.

### Confirmation

Milestone 4 is planned to end only when killing a SQL node drops only its own connections, and when storage machines can be added and
removed under load with only errors that can be retried.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0025](0025-one-foundationdb-transaction.md) on transactions, [ADR-0041](0041-two-foundationdb-clients.md) on the client,
[ADR-0058](0058-long-transactions-later.md) on transactions beyond the limits, and [ADR-0018](0018-foundationdb-8.md) on the version.

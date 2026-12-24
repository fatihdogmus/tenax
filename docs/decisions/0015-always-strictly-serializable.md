---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0015: Run every isolation level as strictly serializable

## Context and problem

PostgreSQL lets a client choose an *isolation level*: how much a transaction may notice of others that run at the same time. Its
default is `read committed`. FoundationDB, the store under Tenax, gives *strict serializability*. This means that the result is the
same as if the transactions had run one at a time, and that a transaction which finished before another began comes first in that
order. What does Tenax do when a client asks for a weaker level?

## Considered options

* **Run every level as strictly serializable**
* **Offer PostgreSQL's `read committed` with lock waiting,** which is put off until after v1.0
  ([ADR-0040](0040-long-transactions-later.md))

## Decision

We chose **strictly serializable for every isolation level**. The reason was not written down at the time.

`SHOW transaction_isolation` reports the level the client asked for, `read committed` by default, as PostgreSQL does. A conflict
found at commit is error `40001` (`serialization_failure`): the transaction did not happen, and the client may run it again.

The details are in [transactions.md](../transactions.md#isolation-and-the-view-of-the-data).

### Consequences

* Good, because a program never gets less isolation than it asked for.
* Bad, because programs written for PostgreSQL's `read committed` get more `40001` errors. Where PostgreSQL would wait for another
  transaction, Tenax may fail at commit.
* Bad, because no code that retries after `40001` was found in Gitea or Keycloak. Tenax retries some single statements by itself
  ([ADR-0045](0045-retry-only-whole-transactions.md)), but a failed `BEGIN ... COMMIT` block reaches the user as an error.
* Bad, because a `read committed` transaction keeps one view of the data ([ADR-0044](0044-view-at-first-statement.md)). Later
  statements do not get a newer one, as they do in PostgreSQL.
* Bad, because `SHOW` does not tell which level really runs.

### Confirmation

Milestone 4 ends only when the simulated partition tests run without a violation of strict serializability
([ADR-0051](0051-replay-commits.md)).

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Lock waiting and `read committed` as PostgreSQL has it are planned for after v1.0
([long-transactions.md](../future/long-transactions.md)). Milestone 7 measures how often the two applications fail with `40001`.

Related: [ADR-0014](0014-one-foundationdb-transaction.md) on the transaction model, [ADR-0016](0016-row-locks-conflict.md) on row
locks.

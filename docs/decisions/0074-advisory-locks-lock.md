---
status: accepted
date: 2026-12-25
decision-makers: owner
---

# ADR-0074: Advisory locks really lock

## Context and problem

An *advisory lock* is a lock on a number that only the application understands: `pg_advisory_lock(42)`. Applications use it mostly so that two of their
servers do not change the database schema at the same time. PostgreSQL makes the second one wait. In Tenax nothing waits for a lock
([ADR-0016](0016-row-locks-conflict.md)), and the plan left open what these functions do. Three of twelve recorded applications call them at their first start
([evidence](../audit/applications.md)).

## Considered options

* **A real lock,** seen by all servers of the cluster
* **An error** (`0A000`)
* **Say yes and lock nothing**

## Decision

We chose **a real lock**. It is kept in FoundationDB, so that it holds between all SQL nodes, and it ends with its session or transaction, as in PostgreSQL.

**How it works is not decided here.** The design comes to the owner as a proposed record before Milestone 3, and nothing is built before that. It must answer:

* What happens to the lock of a server that has stopped, and of one that is only cut off and still believes it has the lock.
* How a session waits without holding a thread ([thread rule](0001-fdb-callbacks.md)).
* What the lock means for a transaction whose view of the data is older than the lock.

`LOCK TABLE` and `lock_timeout` are still open, and are decided at the same time.

### Consequences

* Good, because applications that protect their migrations this way can start, and are protected.
* Bad, because it is the first thing in Tenax that waits for another session.
* Bad, because a lock over a network can be lost without its owner noticing at once. PostgreSQL does not have this problem.

### Confirmation

A simulated cluster under faults never has two sessions that both hold the same lock and both commit. The details follow with the design.

## Pros and cons of the options

### An error

* Good, because it is honest and costs nothing.
* Bad, because Redmine, Umami and Unleash could not start.

### Say yes and lock nothing

* Good, because applications start.
* Bad, because two servers could change the schema at once and damage it, and nobody would see why.

## More information

The design that this record asks for is [ADR-0079](0079-advisory-locks-with-a-fence.md). What `LOCK TABLE` and `lock_timeout` do is in
[transactions.md](../transactions.md#advisory-locks).

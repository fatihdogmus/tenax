---
status: accepted
date: 2026-12-25
decision-makers: owner
---

# ADR-0079: An advisory lock is a record in FoundationDB, and losing it stops its owner from committing

## Context and problem

[ADR-0074](0074-advisory-locks-lock.md) decided that advisory locks (`pg_advisory_lock(42)`) really lock, for all servers of the cluster, and left open
how. In PostgreSQL, one process knows all locks and sees at once when a session ends. Tenax has several servers that know each other only through
FoundationDB, and one of them can stop, or be cut off while it still believes that its sessions hold their locks. How does a lock work so that two
sessions never both change data under it?

## Decision drivers

* Two sessions that hold the same lock never both commit, whatever fails.
* Whoever gets the lock sees everything that the one before has committed. Applications check after `pg_advisory_lock` whether the work is already done.
* A waiting session holds no thread and no place among the running statements. Otherwise, waiting sessions could keep out the one that they wait for.
* Sessions without advisory locks pay nothing.

## Considered options

* **A record with a fence:** the lock is a key in FoundationDB, and its owner's commits depend on that key
* **A lock with only a time limit,** as many lock services have it
* **Conflicts instead of waiting,** as for [row locks](0016-row-locks-conflict.md)
* **One server that manages all locks,** and that the others ask over the network

## Decision

We chose **a record with a fence**, because it is the only option that keeps the first driver without a network between the servers. It uses parts that exist:
the [server number](../server.md#the-server-number) with its rules for dead servers, watches, and the [renewed snapshot](0061-renew-the-snapshot.md).

* **Taking.** Each owner has a key of its own under the lock. It names the server, by the 16 random bytes of its record, and the session. Taking a
  lock is a small transaction of its own. It reads all owners of the lock, and those that wait, and writes its key if nobody is in the way. FoundationDB
  lets only one of two such transactions commit.
* **The fence.** As long as a session holds a lock, each of its writing transactions reads the owner's key in the FoundationDB transaction that commits. If
  the key is gone, nothing is written, and the session ends. Whoever removes the key also makes every commit fail that the old owner still has under way,
  because the commit depends on what it read.
* **A stopped server.** An owner whose server has no record any more counts as gone. The next session that wants the lock removes its key and takes the
  lock.
* **A server that is cut off.** When it can no longer trust its number, after 20 seconds, it ends its sessions that hold advisory locks. Others may take
  the locks only after 30 seconds. So the application normally learns of the loss before anybody else has the lock.
* **Waiting.** A session that has to wait writes a key into a line for this lock, and the first in the line is served first. One task per server watches
  the locks that its sessions wait for, and looks again every few seconds in case a server has died. A cancel request, `statement_timeout`,
  `lock_timeout` (`55P03`) and a lost client end the wait.
* **Two sessions that wait for each other.** After `deadlock_timeout`, a waiting session reads who waits for whom. If it finds a circle, it leaves the
  line in the same transaction and fails with `40P01`, as in PostgreSQL. So only one of them fails.
* **The view of the data.** Taking a lock does not itself begin the transaction's view, but the query that calls the function does. If the
  transaction has a view when it gets the lock, its snapshot is renewed, and it fails with `40001` if somebody has changed what it read.
* **The end.** A lock of a transaction ends in the same commit as the transaction, or right after a rollback. A lock of a session ends with
  `pg_advisory_unlock`, `DISCARD ALL` or the session.

The rules are in [transactions.md](../transactions.md#advisory-locks), with those of `LOCK TABLE` and `lock_timeout`.

### Consequences

* Good, because a lost lock can delay work, but never damage data in Tenax.
* Good, because transactions without such locks do nothing extra.
* Bad, because after the crash of a server its locks stay for 30 to 45 seconds. PostgreSQL frees them at once. After an ordinary stop they are free at
  once here too.
* Bad, because the fence protects only data in Tenax. An application that sends an e-mail or writes a file under a lock can do so twice, if its server is
  cut off and the application does not notice.
* Bad, because a lock costs one commit to take and one to release. In PostgreSQL both happen in memory.
* Bad, because a transaction that reads first and takes the lock afterwards can fail with `40001` where PostgreSQL would go on.
* Bad, because it is a second way to wait, beside the statement queue.

### Confirmation

* A model in [`testkit prove`](../../testkit/README.md#proofs), before anything is built. It fails if the fence, the check of the dead server or the
  renewal after the lock is missing.
* [Milestone 5.5](../plan/milestone-5.5.md): a simulated cluster under faults never has two sessions that both hold the same lock and both commit, no lock
  outlives its session for good, and of each circle exactly one session fails.
* The same generated sequences of lock calls from several sessions give the same answers on PostgreSQL 18.

## Pros and cons of the options

### A lock with only a time limit

* Good, because it needs neither a fence nor a change in transactions.
* Bad, because an owner that was paused for longer than the limit goes on and commits while another one holds the lock.

### Conflicts instead of waiting

* Good, because nothing new is needed for `pg_advisory_xact_lock`: two transactions with the same number conflict.
* Bad, because locks of a session cover many transactions, and those are what applications use to protect a change of their schema.
* Bad, because the second server of an application would fail at its start instead of waiting.

### One server that manages all locks

* Good, because taking a lock is fast, and one place sees who waits for whom.
* Bad, because the servers would need a protected network between them and a way to agree on who manages, and the fence would still be needed.

## More information

* Nothing of this had been tried when the decision was made. That is why the model comes first.
* **Corrected by the owner on 2026-12-31.** The fence first said that a commit only *declares* the owner's key as read. The model showed that this is too
  weak: a server that slept through the loss of its lock and then begins a new transaction finds no change since that beginning, and commits. So the
  commit really reads the key.
* **Corrected by the owner on 2027-01-01.** The record first said only that taking a lock does not begin the view. For a client, the query that calls
  the function begins it. The renewal keeps the promise that whoever gets the lock sees what the one before has committed.
* Why a time limit alone is not enough: Martin Kleppmann, ["How to do distributed locking"](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html).
* Who uses such locks: [twelve applications](../audit/applications.md).
* Row locks that wait stay a matter of [ADR-0040](0040-long-transactions-later.md). The line of waiting sessions could serve them too.

---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0014 (one FoundationDB transaction, and the five-second limit), ADR-0040 (long transactions fail in v1.0), ADR-0054 (a transaction keeps its catalog until it ends)
amended-by: ADR-0071
---

# ADR-0061: A transaction renews its snapshot instead of ending after five seconds

## Context and problem

Every read of a transaction comes from one snapshot, which is one version of the database. FoundationDB keeps a version for about five
seconds. After that, reads and the commit fail. [ADR-0014](0014-one-foundationdb-transaction.md) runs one SQL transaction as one FoundationDB
transaction, so an SQL transaction dies after five seconds even if nobody touched its data. Real applications do this: Keycloak's first
start holds a transaction open for about 11 seconds, and Gitea runs Git commands inside open transactions. How can a transaction live longer
without weaker guarantees and without storing old versions ourselves?

## Decision drivers

* Results stay strictly serializable: as if transactions ran one after another, in the order of real time.
* Short transactions pay nothing.
* Nothing new is stored in the database.
* One developer can build it and prove it.

## Considered options

* **Renew the snapshot**: prove that everything read so far is unchanged, then continue at a newer version
* **Keep the five-second limit**
* **Write intents and old versions** in the database, as in Percolator ([long-transactions.md](../future/long-transactions.md))
* **Replay the statements** on a new snapshot and compare the results

## Decision

We chose **renewing the snapshot**, because it removes the time limit for transactions whose data nobody changes, keeps the guarantee of
[ADR-0015](0015-always-strictly-serializable.md), and stores nothing.

`tenax-txn` remembers everything a transaction has read. Before the snapshot gets too old, a small helper transaction asks FoundationDB
whether any of it changed. If not, the SQL transaction continues at a newer version. One SQL transaction then uses several FoundationDB
transactions one after another, but only the last one writes.

The recorded reads and the interface are built in Milestone 2, the renewal itself in Milestone 3. The protocol is in
[transactions.md](../transactions.md#renewing-the-snapshot).

There is no setting of our own for the longest transaction, because PostgreSQL's `transaction_timeout` does the same.

### Consequences

* Good, because idle and slow transactions survive while their data is quiet. Long scans of quiet tables do too.
* Good, because short transactions do no extra work in FoundationDB.
* Good, because later steps need the same part: the recorded reads.
* Bad, because a transaction whose data changes still fails with `40001`, and the longer it runs, the likelier that is. A long report over
  busy tables is not helped.
* Bad, because the 10 MB limit stays, and what was read counts towards it: about 110,000 single rows, or any number of rows in one range.
* Bad, because every open transaction that has read something causes one small commit every few seconds, even when idle. 1,000 idle
  transactions cost about a fifth of a core each on the log process and on the process that runs the commits. The cost grows with what was
  read: 1,000 transactions with 1,000 rows each are more than one Tenax server can renew.
* Bad, because a recovery of FoundationDB still ends all open transactions that write.
* Bad, because the details are subtle. We built 14 plausible mistakes into a model, and each one led to a wrong result without an error.

### Confirmation

* `pkg/verify` proves the protocol. It fails for each mistake in the list of the [evidence](evidence/0061-renew-the-snapshot.md), above all when a
  transaction continues at the helper's own version, or keeps a read that no helper covered.
* `SimKvStore` gives several transactions the same commit version, as FoundationDB does. Otherwise the "minus one" cannot be tested.
* The history checker passes with transactions that live for many renewals.
* A test with a real cluster keeps transactions open for 30 seconds. Those whose data nobody changed commit, all others get `40001`.

## Pros and cons of the options

### Keep the five-second limit

* Good, because there is nothing to build.
* Bad, because Keycloak needs a special installation ([Keycloak's first start](../choices.md#the-first-start-of-keycloak)), and Gitea may fail on large repositories.

### Write intents and old versions

* Good, because it also lifts the 10 MB limit, and other transactions cannot make a long writer fail.
* Bad, because it is by far the largest option, slows writes down (Percolator measured 0.23 of the raw write speed) and needs its own check
  of reads to keep strict serializability.

### Replay the statements

* Good, because it also helps when data changed but the visible results did not.
* Bad, because a long transaction would be repeated from the start every few seconds. It fits the commit better, and would be a record of its
  own.

## More information

* [Evidence](evidence/0061-renew-the-snapshot.md): the model, the mistakes and the measurements on a real cluster. The model is
  [next to it](evidence/0061-renew-the-snapshot/) until it moves into the tests of `tenax-txn` in Milestone 2.
* The idea: [FoundationDB forum, "Layer for read-write transactions lasting longer than 5 seconds"](https://forums.foundationdb.org/t/layer-for-read-write-transactions-lasting-longer-than-5-seconds/1318),
  posts 8 and 10. Nobody there reports having built it.
* A relative with the same check: CockroachDB's "read refresh", [SIGMOD 2020](https://rcs.uwaterloo.ca/~ali/cs854-f23/papers/cockroachdb.pdf),
  section 3.4. It runs in production there, but on another storage system.
* All transactions of one commit batch get the same version: FoundationDB developer guide 8.0.1, "How Versions are Generated and Assigned".
* The layer of [ADR-0040](0040-long-transactions-later.md) is still planned for after v1.0, for transactions over 10 MB and for waiting on locks.
* Look again if Milestone 7 shows that long transactions of real applications mostly fail to renew.

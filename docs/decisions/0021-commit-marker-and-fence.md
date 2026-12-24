---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0021: Settle an unknown commit with a marker and a fence

## Context and problem

After some errors nobody knows whether a commit happened: FoundationDB's `commit_unknown_result`, `transaction_timed_out` and
`cluster_version_changed`, and a commit that was cancelled after it was sent. After a time-out or a version change the commit may
still happen later. If Tenax runs the transaction again and the first one also lands, the writes are applied twice. How does Tenax
find out what happened?

## Considered options

* **A marker and a fence**
* **A marker only:** each transaction writes a key, and afterwards we look whether it is there
* **Rely on the check inside `libfdb_c`,** FoundationDB's C library
* **FoundationDB's automatic idempotency,** its own protection against applying a commit twice

## Decision

We chose **a marker and a fence**, because it can stop the first commit from landing late.

* Every writing transaction writes a marker key of its own, and declares that key as read. FoundationDB then fails the commit if
  another transaction has written the key meanwhile.
* After an unknown outcome, a new transaction reads the marker. It may say that the commit happened, or that it was stopped before.
  If there is no marker, the new transaction writes "did not commit" into the key. This is the fence: once it is committed, the
  first commit can never happen.
* Old markers are deleted after a time limit, 15 minutes by default. If the marker may already have been deleted, or Tenax cannot
  settle the question before a deadline, the client gets error `08007` (`transaction_resolution_unknown`) and the connection is
  closed.

Blood's *linear types*, values that the compiler forces you to use exactly once, make forgetting this check a compile error.

The details are in [transactions.md](../transactions.md#unknown-commits).

### Consequences

* Good, because a transaction that is repeated after the fence cannot be applied twice.
* Bad, because every writing transaction writes an extra key, and a background task has to delete old ones.
* Bad, because settling an unknown commit needs one more transaction, which can fail too.
* Bad, because with `08007` the client does not learn whether its changes were saved.

### Confirmation

Milestone 2 ends only when `pkg/verify`, Blood's model checker, proves that the protocol stays correct when the first commit lands
at any time during or after the check. The check must fail when the fence is removed from the model.

## Pros and cons of the options

### A marker only

* Bad, because a missing marker proves nothing: the first commit may still be on its way and land after the look.

### Rely on the check inside `libfdb_c`

* Bad, because the library makes sure that the commit is no longer on its way only for `commit_unknown_result`, not for the other
  errors.
* Bad, because the client planned in Blood must not depend on it ([ADR-0030](0030-two-foundationdb-clients.md)).

### FoundationDB's automatic idempotency

* Bad, because it is "not ready for general use" in FoundationDB 8.0.1.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Whether Tenax then repeats the transaction by itself follows [ADR-0045](0045-retry-only-whole-transactions.md).

---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0016: Row locks conflict instead of waiting

## Context and problem

In PostgreSQL, `SELECT ... FOR UPDATE` locks the rows it returns, and another transaction that wants them waits. FoundationDB, the
store under Tenax, does not block on row locks. It only checks for conflicts at commit. It does this with *conflict ranges*: keys
that a transaction declares as read or as written. A commit fails if another transaction has meanwhile committed a write to a key
that this one declared as read. What should the locking clauses do?

## Considered options

* **Turn the locking clauses into conflict ranges**
* **Reject `FOR UPDATE` with an error**
* **Wait for locks as PostgreSQL does,** with a lock layer of our own, put off until after v1.0
  ([ADR-0040](0040-long-transactions-later.md))

## Decision

We chose **conflict ranges**, because rejecting `FOR UPDATE` would make many unmodified applications fail.

* `FOR UPDATE` and `FOR NO KEY UPDATE` declare each returned row as read and as written. Two transactions that lock the same row at
  the same time cannot both commit. The loser gets error `40001`, a conflict that the client may retry.
* `FOR SHARE` and `FOR KEY SHARE` declare each returned row as read only.
* A transaction that only locked rows with `FOR UPDATE` or `FOR NO KEY UPDATE` counts as a writing one, so that it is checked for
  conflicts. One that only used the two share clauses counts as reading, because it promises nothing after it ends. This rule was
  added in commit `f4b4a8b`.
* `NOWAIT` is error `0A000` (`feature_not_supported`). `SKIP LOCKED` has its own record ([ADR-0046](0046-skip-locked-opt-in.md)).

The details are in [transactions.md](../transactions.md#row-locks).

### Consequences

* Good, because statements with these clauses run unchanged, and two transactions that use `FOR UPDATE` on the same row at the same
  time cannot both commit.
* Bad, because nobody waits: the loser learns of the conflict at commit, and the whole transaction has to run again.
* Bad, because a program that does not retry after `40001` gets an error. No code that retries after it was found in Gitea or
  Keycloak.
* Bad, because `NOWAIT` does not work.

### Confirmation

Milestone 3 ends only when two transactions that `SELECT ... FOR UPDATE` the same row never both commit.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Lock waiting is planned for after v1.0 ([long-transactions.md](../future/long-transactions.md)).

Related: [ADR-0015](0015-always-strictly-serializable.md) on isolation, [ADR-0021](0021-commit-marker-and-fence.md) on writing
transactions.

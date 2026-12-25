---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0019: `COPY` loads everything or nothing, and is split only on request

## Context and problem

`COPY` is PostgreSQL's command for loading many rows at once. A SQL transaction in Tenax is one FoundationDB transaction
([ADR-0014](0014-one-foundationdb-transaction.md)), which writes at most 10 MB and lasts about 5 seconds. Large loads do not fit.
Should Tenax split them into several transactions?

## Considered options

* **Split large loads automatically,** as a draft of the plan did before the first commit
* **Refuse large loads by default, and split only when the user asks**

## Decision

We chose **to refuse by default and to split only on request**, because a plain `COPY` then keeps its promise: all rows or none.
Splitting gives that up, so the user has to ask for it.

* By default, a `COPY` over 10 MB fails and writes nothing. The error's `HINT` names both ways to allow splitting.
* A session asks with `SET tenax.copy_chunked = on`. One statement asks with `WITH (CHUNKED true)`, and this wins over the session.
* A split load commits in parts of about 1 MB. If it fails partway, the earlier parts stay, and the error says how many rows were
  committed.
* A split `COPY` inside `BEGIN ... COMMIT` is an error.

The details are in [transactions.md](../transactions.md#limits-and-copy).

### Consequences

* Good, because nobody gets a half-loaded table without having asked for splitting.
* Bad, because a large `COPY` that PostgreSQL accepts fails in Tenax until the user changes the statement or the session.
* Bad, because a split load that fails leaves some of its rows in the table.
* Bad, because a large load cannot be both split and part of a larger transaction.

### Confirmation

Milestone 3 ends only when `COPY` tests pass: a default `COPY` over 10 MB writes nothing and names both ways to split, a split one
loads fully, a split one that fails partway reports exactly the committed rows, and a split one inside an explicit transaction is
rejected.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

The same idea, batches that the user must ask for, is planned for large `UPDATE` and `DELETE` statements in
[Milestone 9](../plan/milestone-9.md). Larger or longer atomic loads need the work planned for after v1.0
([ADR-0040](0040-long-transactions-later.md)).

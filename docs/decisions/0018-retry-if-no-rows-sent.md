---
status: superseded by ADR-0045
date: 2026-12-24
decision-makers: owner
---

# ADR-0018: Retry an autocommit statement if no rows were sent

## Context and problem

A statement sent without `BEGIN` runs in a transaction of its own that commits by itself. This is called *autocommit*. Tenax finds
conflicts at commit, and a conflict is error `40001`, after which the transaction can be run again. For an autocommit statement,
Tenax could run it again itself. When is that allowed?

## Considered options

* **Retry an autocommit statement, but only if no result rows have been sent to the client**

No other options were written down.

## Decision

We chose **to retry an autocommit statement by itself only if no result rows have been sent to the client yet**. The reason was not
written down at the time.

The time between tries varies, which is called *jitter*. The jitter is deterministic, so that a simulated run can be repeated.

The details are in [transactions.md](../transactions.md#automatic-retry).

### Consequences

* Good, because a client that sends a single statement is spared `40001` errors.
* Bad, because a statement that has already sent rows is not retried, and the client has to handle `40001` itself.
* Bad, because transactions that the client opens with `BEGIN` get no help.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

It was replaced because the rule was not strict enough. It looked only at result rows, and it did not say that statements which
arrive together share one transaction. Repeating only the last of them loses the writes of the others. The successor is
[ADR-0045](0045-retry-only-whole-transactions.md).

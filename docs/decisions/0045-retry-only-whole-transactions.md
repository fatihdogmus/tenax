---
status: accepted
date: 2026-12-24
decision-makers: owner
supersedes: ADR-0018
amended-by: ADR-0065
---

# ADR-0045: Retry by itself only a single statement of which nothing was sent

## Context and problem

A conflict is error `40001`, and the transaction can then be run again. For a statement without `BEGIN`, Tenax may do this itself.
The transaction is then *implicit*: the server opens and commits it. Statements that arrive together, in one simple query or before
one `Sync` of the protocol, share one implicit transaction. When may Tenax repeat without telling the client?

## Considered options

* **Retry only a single statement of which nothing was sent**
* **Retry an autocommit statement if no result rows were sent** ([ADR-0018](0018-retry-if-no-rows-sent.md)), the rule until then

## Decision

We chose **to repeat only when both of these are true**:

* the transaction is implicit, and the failed statement is its **only** statement;
* nothing about it has been sent to the client: no rows, command tags, notices or `COPY` messages.

The first condition is there because repeating only the last statement of a shared transaction would lose the writes of the others,
while the client is told that all succeeded. In that case the client gets `40001`. The reason for the second condition was
not written down at the time.

A repeat starts as if the first try had never happened, except that used sequence numbers stay used. The number of tries is limited.

The details are in [transactions.md](../transactions.md#automatic-retry).

### Consequences

* Good, because a group of statements that hits a conflict applies completely or not at all.
* Bad, because batches and pipelines of several statements get no retry, and their clients must handle `40001`.
* Bad, because a `BEGIN ... COMMIT` block gets no retry either. No code that retries after `40001` was found in Gitea or Keycloak.
* Bad, because a repeat may leave gaps in sequences.

### Confirmation

Milestone 3 ends only when a group of writes that hits a conflict applies completely or not at all, as a simple query and as a
pipeline. That test must fail when the last statement alone may be retried. A test also covers each rule of the automatic retry,
and the regression files run with every autocommit statement forced to retry once.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f4b4a8b`.

It came out of a study of YugabyteDB, which had this mistake in every version until 2024
([advisory](https://docs.yugabyte.com/stable/releases/techadvisories/ta-21297/)).

The same rule holds when Tenax repeats after an unknown commit that did not happen
([ADR-0021](0021-commit-marker-and-fence.md)).

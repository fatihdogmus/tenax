---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0075 (when something counts as sent)
---

# ADR-0100: "Nothing was sent" means that no byte has left the server

## Context and problem

After a conflict, Tenax may repeat a single statement by itself, but only if nothing about it was sent to the client.
[ADR-0075](0075-retry-only-whole-transactions.md) lists what counts as sent: rows, command tags, notices and `COPY` messages. The protocol has more
messages, and the list says nothing about them, for example the description of the columns. If that was sent and another session changes the table
before the second try, the client reads the new rows with the old description. When exactly may a statement still be repeated?

## Decision drivers

* The client never sees parts of two tries.
* As many conflicts as possible are repeated without the client noticing.
* The rule can be tested without a list that has to be kept complete.

## Considered options

* **Hold the answer back, and count bytes that left the server**
* **A list of messages that count as sent,** as in ADR-0075, made complete
* **Send at once, and never repeat** a statement that returns rows

## Decision

We chose **holding the answer back and counting bytes**, because one buffer then answers the question for every message, also for ones we forgot.

While a statement may still be repeated, its whole answer waits in a buffer in memory. It goes out when the commit has succeeded. It also goes out
earlier if the buffer is full or the client asks for it with `Flush`. From the first byte on there is no repeat, and a conflict becomes `40001`.
Before that, a repeat simply empties the buffer.

The buffer and its size are part of the message writer in Milestone 1. The automatic retry uses it from Milestone 3 on. The first condition
of ADR-0075, a single statement in its own transaction, does not change. The rules are in [transactions.md](../transactions.md#automatic-retry).

### Consequences

* Good, because "may I repeat?" is one comparison and not a list.
* Good, because `INSERT ... RETURNING` can be repeated, as long as its rows fit into the buffer.
* Good, because small answers leave in one piece, which saves calls to the operating system.
* Bad, because the first row of a writing statement arrives only after the commit, unless the answer is larger than the buffer.
* Bad, because a driver that sends `Flush` early never gets a repeat. Which drivers do that is not known.
* Bad, because each running statement can hold a full buffer. It counts towards the server's memory budget.

### Confirmation

* A property test forces a conflict at every point of a statement. The client's side of the connection never holds bytes of two tries.
* Milestone 3: `INSERT ... RETURNING` on a hot row gets no `40001` while its answer fits, and gets one when the buffer is set to one byte.

## Pros and cons of the options

### A complete list of messages

* Good, because harmless messages such as "statement parsed" could leave early.
* Bad, because every new message needs a decision, and a forgotten one shows the client a mix of two tries.

### Send at once and never repeat

* Good, because the first row arrives early, as in PostgreSQL.
* Bad, because writes with `RETURNING`, which ORMs use for new keys, would always pass conflicts on to the application.

## More information

* PostgreSQL also collects its answers, in a buffer of 8 kB, and in the extended protocol it even writes the command tag before the commit. A
  client must expect an error at any point ([message flow](https://www.postgresql.org/docs/18/protocol-flow.html)).
* The reason why sent output cannot be taken back is explained in Bernstein, Hadzilacos and Goodman,
  [Concurrency Control and Recovery in Database Systems](https://www.microsoft.com/en-us/research/people/philbe/book/), section 1.2.
* CockroachDB (at `v23.2.15`, read for ideas) holds back 16 kB by default. We found no measurement behind that number.
* Look again when Milestone 7 has measured the size of answers and how often `Flush` ends the right to repeat.

---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0088 (what a statement that waits for its client holds)
---

# ADR-0101: A slow client holds a limited amount of memory, and never a thread

## Context and problem

A client may read a result slowly, stop reading, or fetch 100 rows and think for a while. PostgreSQL then simply waits: each client has its own
process, and its view of the data stays valid. Tenax cannot do that. Every waiting task holds one of a few hundred threads
([ADR-0001](0001-fdb-callbacks.md)), so some hundred clients that stop reading would stop a server. And FoundationDB keeps a view of the data for
about five seconds. After that, the view must be [renewed](0096-renew-the-snapshot.md), which fails if the data has changed. So a large result can
fail halfway because the *client* was slow. What does a slow client hold?

## Decision drivers

* One client cannot harm the others.
* Results that work on PostgreSQL work on Tenax as often as possible.
* Memory has a known limit.

## Considered options

* **Read ahead of the client into memory up to a limit, and pause without a thread**
* **Send at the client's speed,** as PostgreSQL does
* **Collect the whole result first,** then send it

## Decision

We chose **reading ahead up to a limit, and pausing without a thread**, because the speed of the client then matters only for results that do not
fit into memory.

* Sending never blocks a task. If the client's connection is full, the rest waits as data, and the few tasks that watch idle connections send it when there is room.
* The statement goes on reading while the client is behind, until the session's limit is reached. If the whole result fits, the view of the data is no
  longer needed.
* At the limit the statement pauses. It gives its place among the running statements back and keeps only memory. Its view of the data is renewed like
  that of any other open transaction. When the client has read enough, it goes on. If the view could not be renewed, it fails with an error whose hint
  names the slow client.
* The same holds for results that are fetched in portions, inside and outside `BEGIN`.
* A connection that takes nothing for a set time is closed.

The writer that never blocks is built in Milestone 1, because it is hard to add later. Reading ahead comes with the executor in Milestone 3. The rules
are in [foundationdb.md](../foundationdb.md#slow-clients).

### Consequences

* Good, because clients that stop reading cost memory, which is counted, and no threads.
* Good, because most results no longer depend on how fast the client is.
* Bad, because a large export from a busy table can still fail with a slow client, which never happens in PostgreSQL. Such exports have to be split
  into portions by key.
* Bad, because a statement whose result nobody finishes reading does more work than in PostgreSQL. It may, for example, use up more numbers of a sequence.
* Bad, because operators must be able to stop and go on in the middle of a result.

### Confirmation

* Milestone 1: with 1,000 clients that stop reading, other clients still get answers at the same rate.
* Milestone 3: a result below the limit arrives completely although the client reads for longer than five seconds. One above the limit
  arrives completely or fails with the named error, but never with missing rows.
* Rows that were read ahead and never sent cause no conflict.

## Pros and cons of the options

### Send at the client's speed

* Good, because it needs almost no memory.
* Bad, because it holds a thread, a place and the view of the data, so that slow clients break their own queries and those of others.

### Collect the whole result first

* Good, because it is simple, and a statement either fails before its first row or not at all.
* Bad, because the first row arrives late, and every large result needs its full size in memory.

## More information

* PostgreSQL blocks when it writes to a client. libpq's manual leaves it to the client to avoid that both sides wait for each other
  ([pipeline mode](https://www.postgresql.org/docs/18/libpq-pipeline-mode.html)).
* Why the connection to the client is part of a server's planning: [Architecture of a Database System](https://web.archive.org/web/2023id_/https://dsf.berkeley.edu/papers/fntdb07-architecture.pdf), section 2.1.4.
* How a connection can seem alive although nobody reads: [When TCP sockets refuse to die](https://blog.cloudflare.com/when-tcp-sockets-refuse-to-die/).
* Blood 0.0.22 has sockets that do not block, and can wait until one is writable (read in `std/sys` and `std/os.blood`, not tried).
* No source describes this for a database whose views of the data end after seconds. The combination is ours, and is not tested.

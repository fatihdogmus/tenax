---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0099: The cancel key names its server, and other servers pass the request on

## Context and problem

When a user presses Ctrl-C, or a driver's time limit for a query runs out, the client opens a *second* connection and sends a cancel request with
a number and a secret that it got at login. Tenax runs several servers behind a load balancer, which may send this second connection to any of them. A
server that does not know the number ignores the request, as PostgreSQL's protocol asks. With three servers and a random choice, two of three cancels do
nothing, and nobody is told. How does a cancel reach the right server?

## Decision drivers

* It works with today's clients. Most of them use protocol 3.0, where number and secret have 8 bytes together.
* A cancel comes without a login, so a stranger must not be able to cause much work with it.
* It can run in simulation, and needs no network between the SQL servers.

## Considered options

* **The number names the server, and requests are passed on through FoundationDB**
* **The number names the server, and requests go directly from server to server**
* **Ignore cancels that arrive at the wrong server**
* **Ask the load balancer** to send all connections of one client to the same server

## Decision

We chose **a number that names the server, passed on through FoundationDB**, because the servers can already reach it, and it needs no new open port.

Each running server has a small number of its own. The process number that a client gets, the one that `pg_backend_pid()` shows, consists of
the server's number and a session number. The secret stays random. A server that receives a cancel for another one writes it into a mailbox key in
FoundationDB. The owner watches its mailbox, compares the secret and cancels the statement. The number of requests under way is limited, and more are
dropped.

Milestone 1 fixes the number and lets the model send a cancel to the wrong server. Milestone 2, which brings FoundationDB, adds the mailbox. It must
work before Milestone 4 puts three servers behind a load balancer. The rules are in [foundationdb.md](../foundationdb.md#cancel-requests).

### Consequences

* Good, because Ctrl-C and the time limits of drivers work behind any load balancer.
* Good, because `pg_cancel_backend()` for a session on another server takes the same way.
* Bad, because a misdirected cancel costs one commit, and a stranger can cause it. Hence the limit.
* Bad, because it fails while FoundationDB is in trouble. `statement_timeout` still works then, because it is local.
* Bad, because the number of servers and of sessions per server is limited by the bits: 2,047 and about one million.
* Bad, because a cancel arrives a little later than with a direct connection. How much is not measured.

### Confirmation

* Milestone 1: the model of the session proves that a cancel at the wrong server, a late one and a repeated one never disturb another session or an idle one.
* Milestone 4: with three servers behind the load balancer, each of 100 cancelled statements ends early.
* A test floods one server with invented cancels. The rate of commits stays below the limit, and other clients notice nothing.

## Pros and cons of the options

### Directly from server to server

* Good, because it is faster and does not depend on FoundationDB. CockroachDB and PgBouncer do it this way.
* Bad, because servers must find each other, and need a port that has to be protected. Tenax has no encryption before Phase 3.

### Ignore them

* Good, because it costs nothing.
* Bad, because a slow query then runs to its end, holds its place in the queue, and a cancelled `UPDATE` may still commit.

### Ask the load balancer

* Good, because it needs no code.
* Bad, because it breaks when clients share an address, and users would have to know about it.

## More information

* PostgreSQL 18 sends a 4-byte secret unless the client asks for protocol 3.2 (`postgres.c`, lines 4273 to 4281), and libpq 18 asks for 3.0 by
  default ([`max_protocol_version`](https://www.postgresql.org/docs/18/libpq-connect.html)).
* PgBouncer has the same problem with several processes and solves it with a `peer_id` in the key. A request is passed on at most three times
  ([configuration](https://www.pgbouncer.org/config.html), "peers").
* CockroachDB (at `v23.2.15`, read for ideas) puts the server's number into the 8 bytes and limits requests from strangers:
  [cancel proposal](https://github.com/cockroachdb/cockroach/blob/v23.2.15/docs/RFCS/20220202_pgwire_compatible_cancel.md).
* FoundationDB tells a client when a key changes, which it calls a
  [watch](https://apple.github.io/foundationdb/developer-guide.html#watches). The mailbox itself is our idea, and is not tested.
* Look again if servers ever get a protected connection to each other for another reason.

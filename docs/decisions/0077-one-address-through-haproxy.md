---
status: accepted
date: 2026-12-25
decision-makers: owner
---

# ADR-0077: Clients reach Tenax at one address, through an HAProxy that we ship

## Context and problem

Tenax runs as several identical servers ([ADR-0006](0006-all-data-in-foundationdb.md)). An application or its connection pool has to find one that works, also after a server was added,
stopped or lost. Until now the design only said "behind any TCP load balancer" and left the rest to the user. PostgreSQL's protocol cannot tell a
client to go to another server. Who sends clients to the right server?

## Decision drivers

* An application is configured with one address, not with a list of servers.
* Stopping, losing or adding a server is hardly noticed.
* Every installation behaves like the one that we test.
* Tenax stays simple. FoundationDB already agrees on data, order and failures.

## Considered options

* **HAProxy, shipped with a configuration that knows Tenax**
* **Tenax servers forward connections to each other,** as a cluster of their own
* **Leave it to the user,** who brings a load balancer
* **A list of servers in every client**

## Decision

We chose **HAProxy with our own configuration**, because it does the only job that is left, and does it well.

* It is part of the Docker Compose file and of the Helm chart, and is tested together with Tenax. HAProxy, Tenax and FoundationDB are separate images.
* It works on connections and never looks into PostgreSQL's protocol. A session stays on its server until it ends.
* Tenax's health check tells it three things: the server is ready, the server is leaving (open sessions stay, new ones go elsewhere), or, by its
  silence, the server is gone (open sessions are cut, so that no client waits for a dead machine).
* Tenax servers get no layer of their own for finding each other or for forwarding clients. What they must know about each other is in FoundationDB.
* It is a recommendation and not a condition. Tenax needs nothing that only HAProxy has, and other TCP load balancers keep working.

How it is set up is in [architecture.md](../architecture.md#how-clients-reach-a-server).

### Consequences

* Good, because applications and pools need one address.
* Good, because faults are tested with the same load balancer that users run.
* Good, because a server can leave without an error for new clients.
* Bad, because every byte takes one more step. The cost is not measured.
* Bad, because a single HAProxy is a single point of failure. Kubernetes runs several behind one address. On own machines, one runs beside each
  application, or two share an address.
* Bad, because Tenax sees HAProxy's address instead of the client's, until it understands the PROXY protocol.
* Bad, because we have one more program to pin, watch for security fixes and explain.

### Confirmation

Exit criteria of [Milestone 4](../plan/milestone-4.md): servers are stopped, killed and added behind HAProxy under load. Milestone 14 repeats it with the Helm chart.

## Pros and cons of the options

### Tenax servers forward connections to each other

* Good, because there is no other program.
* Bad, because a client still needs a first address, and that server can be the one that is gone.
* Bad, because the servers need a protected connection to each other, and a forwarded session depends on two of them.
* Bad, because we would write and test again what load balancers have done for decades.

### Leave it to the user

* Good, because it costs us nothing, and many users have a load balancer already.
* Bad, because the usual settings are wrong for a database: they cut idle connections, spread by turns instead of by open connections, and leave clients
  waiting for a dead server.

### A list of servers in every client

* Good, because there is no extra step and no extra program. Many PostgreSQL drivers can do it.
* Bad, because every application must be changed when a server is added, and each driver does it differently.

## More information

* **Tried** with HAProxy 3.4.10 and stand-ins for the servers: after the health check answered 404, both open connections of that server stayed and four new ones went to the
  other server. When the check got no answer any more, the open ones were cut. The options are
  [`http-check disable-on-404`](https://docs.haproxy.org/3.4/configuration.html) and `on-marked-down shutdown-sessions`.
* HAProxy is under the GPL. We run its official image as a separate program and copy nothing from it, which
  [our rule](../choices.md#no-agpl-gpl-or-source-available-code) allows. Envoy (Apache License 2.0) can do the same with a longer configuration. It was
  not tried.
* Kubernetes' own `Service` also gives one address, but it picks a server without looking at the number of open connections, and it does not cut sessions of a dead one.
* A cancel request may reach any server, which is solved by [ADR-0064](0064-a-cancel-finds-its-server.md).
* Between Tenax and FoundationDB there is never a load balancer: FoundationDB's client finds the right machine itself.
* Look again if the extra step costs a noticeable part of a short query's time.

---
status: accepted
date: 2026-12-25
decision-makers: owner
---

# ADR-0078: Tenax and FoundationDB are deployed, scaled and upgraded separately

## Context and problem

Tenax keeps all data in FoundationDB and none in its own servers ([ADR-0006](0006-all-data-in-foundationdb.md)). That makes it possible to run the two
apart, but does not say that we do. They could also come as one unit, with a Tenax server and a FoundationDB process in the same image on every
machine. How are they delivered and run?

## Decision drivers

* Queries and data grow at different speeds.
* Tenax changes often. The storage below it should be left alone.
* Losing or replacing a Tenax server must not move any data.

## Considered options

* **Two separate deployments,** each with its own image and its own number of machines
* **One unit:** every machine runs both, from one image

## Decision

We chose **two separate deployments**, because the two have different reasons to grow, to restart and to be upgraded.

| | Tenax | FoundationDB |
|---|---|---|
| Add more when | statements use up the processors, or there are too many connections | the data, or the reads and writes of it, become too much for the machines |
| Adding or removing one | takes effect at once, and moves no data | makes FoundationDB move data in the background |
| Upgrade | often, one server after the other | rarely, and by FoundationDB's own rules |

* The image of Tenax holds FoundationDB's client library and never its server.
* A Tenax server needs only the cluster file. So it can also use a FoundationDB cluster that exists already.
* Both may run on the same machine, as separate containers. Docker Compose does that.

### Consequences

* Good, because each side grows only when it has to.
* Good, because a new version of Tenax never restarts the storage.
* Good, because FoundationDB is run with its own tools, such as its Kubernetes operator.
* Bad, because users operate two systems and have to understand both.
* Bad, because every read goes over the network, also when the data happens to be on the same machine.
* Bad, because the client library in the image must fit the version of the cluster. An upgrade of FoundationDB to a new minor version has to be planned together
  with Tenax ([Milestone 14](../plan/milestone-14.md)).

### Confirmation

Exit criteria of [Milestone 4](../plan/milestone-4.md): a Tenax server is added under load, and storage machines are added and removed under load, each without touching the
other side.

## Pros and cons of the options

### One unit

* Good, because there is only one thing to install.
* Bad, because more processors for queries always bring more storage processes with them, and data has to move.
* Bad, because each upgrade of Tenax restarts a part of the storage.
* Bad, because FoundationDB wants its processes placed and sized by their role, which a fixed unit does not allow.

## More information

* An image with both for trying Tenax out on one machine is not ruled out. It would be for demonstrations only, and nothing is planned.
* How clients find the Tenax servers is in [ADR-0077](0077-one-address-through-haproxy.md).
* The number of machines does not help if all writes go to neighbouring keys. [ADR-0011](0011-hash-buckets.md) is about that.

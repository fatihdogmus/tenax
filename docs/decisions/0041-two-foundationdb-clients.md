---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0041: Start with FoundationDB's C client and write one in Blood later

## Context and problem

A *client* is the code through which Tenax talks to a FoundationDB cluster. FoundationDB ships one as a C library, `libfdb_c`. It reports
results from a thread of its own, and Tenax's own simulated network cannot be put under it. A client written in Blood would not have these
limits, but it has to be written first. Which client does Tenax use, and when?

## Decision drivers

* Phase 1 should not have to wait for a new client.
* Tests should be able to simulate the network down to TCP.
* The stack should be written fully in Blood.

## Considered options

* **The C client first, then also a client in Blood, both in v1.0**
* **Only the C client in v1.0**, with the own client after it, and also the link that runs Tenax inside FoundationDB's simulator
  ([ADR-0004](0004-fdbserver-simulator-bridge.md))

## Decision

We chose **the C client first, and a client in Blood in Phase 2**. Phase 1 can be built quickly on the client that FoundationDB
ships. Putting the own client and the simulator link off until after v1.0 was recommended. The owner kept both in v1.0, for the
best testing, because the network can be simulated down to TCP, and for a stack written fully in Blood.

* The C client stays for good, as a fallback that a setting selects, and to compare the new client against.
* The C client is the default until every gate of Milestone 10 passes. Which one is the default then is the owner's decision.
* Writing a FoundationDB server (`fdbserver`) in Blood is out of scope.

The details are in [foundationdb.md](../foundationdb.md#the-client).

### Consequences

* Good, because the engine can be built before the own client exists.
* Good, because the own client can be tested on a simulated network, and needs no threads from a C library.
* Good, because the two clients can be compared with the same generated operations.
* Bad, because two clients have to be maintained.
* Bad, because FoundationDB's internal network protocol is not guaranteed to stay the same across major versions. The own client
  must follow it.
* Bad, because the own client cannot run inside FoundationDB's simulator ([ADR-0004](0004-fdbserver-simulator-bridge.md)).
* Bad, because v1.0 gets more work: its last milestone depends on the own client.

### Confirmation

These are exit criteria of Milestone 10:

* Generated tests cover every supported message of the network protocol, including broken ones.
* The own client and the C client behave the same on generated transactions against a real cluster.
* Simulations of the network down to TCP pass.
* The fault tests on a real cluster from Milestone 4 pass with the own client.

## Pros and cons of the options

### Only the C client in v1.0

* Good, because there is less to build before v1.0.
* Bad, because v1.0 would have neither tests with a network simulated down to TCP nor a stack fully in Blood.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0001](0001-fdb-callbacks.md) on how Tenax waits for the C client, and [ADR-0018](0018-foundationdb-8.md) on the FoundationDB
version.

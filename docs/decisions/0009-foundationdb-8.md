---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0009: Use FoundationDB 8.0 although it is marked as a pre-release

## Context and problem

Tenax keeps all its data in FoundationDB. The releases 8.0.0 and 8.0.1 are marked as *pre-releases*, which means they are not offered as
finished releases. The newest release without that mark is 7.4.8. Which FoundationDB version does Tenax build on?

## Considered options

* **FoundationDB 8.0.1 or later 8.0 patch releases**, with API version 800 (the version of the client interface)
* **FoundationDB 7.4.8**, the newest release that is not marked as a pre-release

## Decision

We chose **FoundationDB 8.0.1 or later, with API version 800**. Why the pre-release was preferred to 7.4.8 was not written down at the time.
The documents only list what Tenax gains from 8.0:

* a smaller C interface, with old features removed;
* `range_digest`, a fingerprint of the stored data that does not depend on how the data is split, planned for checking backups in Phase 3.

The same version is used by the client, the local test clusters and the planned simulation. We take new 8.0 patch releases as they appear.
v1.0 may only be certified on an 8.0 release that is not marked as a pre-release.

The details are in [foundationdb.md](../foundationdb.md#limits) and [postgres-compatibility.md](../postgres-compatibility.md#versions).

### Consequences

* Good, because Tenax can use what is new in 8.0 from the start.
* Bad, because until such a release exists, everything is built and tested on a pre-release.
* Bad, because v1.0 cannot be certified before such a release exists.
* Bad, because new 8.0 patch releases have to be taken as they appear, to keep the risk of a pre-release small.

### Confirmation

Milestone 14 ends only when the certification run completes without violations against an 8.0 release that is not marked as a pre-release.

## Pros and cons of the options

### FoundationDB 7.4.8

* Good, because it is not marked as a pre-release.
* Bad, because it does not have what is new in 8.0.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

The documents also name cleaner builds of FoundationDB's simulator as a gain of 8.0. Since
[ADR-0004](0004-fdbserver-simulator-bridge.md), Tenax does not build FoundationDB for its simulation.

Related: [exact pins](../choices.md#exact-pins) on exact version pins, [ADR-0030](0030-two-foundationdb-clients.md) on the FoundationDB client.

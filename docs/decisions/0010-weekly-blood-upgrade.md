---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0010: Pin Blood to an exact version and upgrade it every week

## Context and problem

Tenax is written in Blood ([ADR-0008](0008-written-in-blood.md)). Blood is pre-alpha, has weekly releases, and a release may break code. A
*pin* is the exact version that the project names and uses. When does Tenax move to a newer Blood?

## Considered options

* **Upgrade between milestones,** which was the recommended option
* **An exact pin with a weekly upgrade**
* **Always use the latest version**

## Decision

We chose **an exact pin with a weekly upgrade**. The reason was not written down at the time.

The upgrade is a change of its own, and it runs every check. If something fails and Tenax cannot be adapted, the old pin stays and the
problem is reported to the Blood project.

This is the one change of a dependency that does not need the owner each time.

The details are in [workflow.md](../workflow.md#working-agreement). The current version is in [VERSIONS.md](../VERSIONS.md).

### Consequences

* Good, because every build uses a known version of Blood until an upgrade has passed the checks.
* Good, because problems with a new release show up in a change that contains only the upgrade.
* Bad, because the upgrade is work that comes back every week, and a release may break code.
* Bad, because a release that cannot be adapted to leaves Tenax on an older Blood.
* Bad, because the owner does not approve each of these changes, unlike other dependency changes.

### Confirmation

Every upgrade has to pass every check. CI, the checks that run on every push, also compares the downloaded Blood archive with its SHA-256
*checksum*, a fingerprint of the file.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0019](0019-exact-pins.md) on exact pins in general, [ADR-0011](0011-work-around-blood.md) on gaps in Blood, and
[ADR-0001](0001-fdb-callbacks.md), whose thread limit is checked again at every upgrade.

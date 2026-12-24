---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0044: Support Linux on x86-64 and arm64 only

## Context and problem

A server has to say on which systems it can be relied on. This covers both the operating system and the processor family, such as
*x86-64* or *arm64*. Every supported system has to be tested. Which systems does Tenax support?

## Considered options

* **Linux on x86-64 and arm64**

No other options were written down.

## Decision

We chose **Linux on x86-64 and on arm64**. The reason was not written down at the time.

macOS may work for development, but it is not supported.

The details are in [architecture.md](../architecture.md#databases-security-and-deployment).

### Consequences

* Good, because only one operating system has to be tested and supported.
* Bad, because people who use macOS have no promise that Tenax works there.
* Bad, because arm64 is planned to be checked less often than x86-64: not on every push, but before each milestone gate. A fault
  that shows only on arm64 can stay unnoticed until then.

### Confirmation

Milestone 14 ends only when the long certification run finds no violation on both Linux x86-64 and arm64. The working rules also ask for an
arm64 run before each milestone gate ([workflow.md](../workflow.md#ci)).

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0056](0056-hosted-ci-only.md) on where the checks run.

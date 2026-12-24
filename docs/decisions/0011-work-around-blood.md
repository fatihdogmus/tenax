---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0011: Work around Blood's gaps instead of forking it

## Context and problem

Blood is pre-alpha, so Tenax may need something that Blood does not do yet, or does wrong. Blood takes no outside *pull requests*: we cannot
send a fix to the project for it to take in. What do we do when Blood blocks us?

## Considered options

* **Work around the gap,** report it to the Blood project and wait for a fix
* **Keep an own fork,** a copy of Blood that we change ourselves
* **Switch to Rust**

## Decision

We chose **to work around the gap, report it and wait**. The reason was not written down at the time.

* A workaround may be a small piece of C inside a package that may already call C ([ADR-0064](0064-three-ffi-packages.md)).
* For the report, we write the smallest program that shows the problem.
* The problem and the workaround are written down in [`evidence/`](evidence/).
* If there is no workaround, work stops and the owner decides.

The details are in [AGENTS.md](../../AGENTS.md#blood-code).

### Consequences

* Good, because we do not have to maintain a fork of a language.
* Bad, because a gap stays until the Blood project fixes it.
* Bad, because workarounds are extra code. One example: a decoder that Blood generates crashed on ordinary queries, so the parser's tree is
  converted by hand ([ADR-0002](0002-parser-linking.md)).
* Bad, because a gap without a workaround stops the work.

### Confirmation

Milestone P, the prototype, ended only when every blocker without a workaround had gone to the owner.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0008](0008-written-in-blood.md) on the choice of Blood, and [ADR-0010](0010-weekly-blood-upgrade.md) on its versions.

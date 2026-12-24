---
status: deprecated
date: 2026-12-24
decision-makers: owner
---

# ADR-0014: Build a throwaway prototype first

## Context and problem

Tenax is built on Blood, a language in a very early state, and on C libraries called from it. Some assumptions about them were risky,
and the engine would be built on top of them. Should work start with the real code right away?

## Considered options

* **Build a throwaway prototype first**
* **Start with Milestone 0 directly,** the first step of the real code

## Decision

We chose **to build a throwaway prototype first**, because it finds blockers in Blood early, before anything is built on them.

The prototype, Milestone P, let `psql` create a table, insert a row and read it back from a real FoundationDB cluster. It had to answer four
questions:

* Can Blood wait safely for FoundationDB, which reports results on its own thread?
* Can PostgreSQL's parser be linked into a Blood package and its result be read safely?
* How fast are simulated transactions in Blood's interpreter, which runs a program without compiling it to machine code?
* Can Blood code run inside FoundationDB's simulator at all?

The plan said to delete the prototype when Milestone 0 starts and to keep only what it taught. It did not have to follow the testing
rules of the engine.

The details are in [PLAN.md](../PLAN.md).

### Consequences

* Good, because all four questions were answered before the engine was built. The answers are
  [ADR-0001](0001-fdb-callbacks.md) to [ADR-0004](0004-fdbserver-simulator-bridge.md).
* Bad, because code was written that was meant to be thrown away.

### Confirmation

Milestone P ended when the `psql` session worked, all four questions were answered with evidence, and the owner had approved Milestone 0.

## Pros and cons of the options

### Start with Milestone 0 directly

* Good, because no throwaway code is written.
* Bad, because a blocker in Blood would be found later, with code already built on it.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

The prototype was built in commit `2c4d284`, answered its questions, and was deleted in commit `1e327f6`. Two source files of its parser
package live on in `parser-ffi/`. The decision is deprecated because its subject is gone. Nothing replaced it.

Related: [ADR-0013](0013-phases-correct-first.md) on the phases.

---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0005: Write Tenax in Blood

## Context and problem

Tenax is a SQL engine on top of FoundationDB. It is meant to be a serious open-source project, built to production standards. In which
programming language should it be written?

## Considered options

* **Blood**

No other options were written down.

## Decision

We chose **Blood**. The reason was not written down at the time. The owner added it on 2026-12-24:

Blood is fast, but more important is how well its programs can be tested. That rests on three pillars:

1. **Declared dependencies.** A service says beforehand what it needs, so a test can replace each part. This matters most for the
   network and the clock: a test controls how they behave, and can try out many different behaviours.
2. **Property-based testing is built in.** A test states a rule, and the computer looks for input that breaks it. This suits the parts of
   the code with many rules of their own.
3. **Deterministic simulation.** Different scenarios can be simulated without anything from outside.

The design uses these parts of Blood:

* **Capabilities that can be swapped.** A function declares what it needs from outside, such as storage, network or clock, and the caller
  supplies it. A test can supply a simulated one.
* **Deterministic simulation.** Several tasks, standing for several nodes, take turns in an order that can be repeated. The same *seed*, the
  number that a random run starts from, gives the same run.
* **`std.Tape`,** a source of random input for tests. A failure is shrunk to a small case that can be replayed.
* **Linear types.** The compiler forces the program to use such a value up. Forgetting to commit or abort a transaction is then an error at
  compile time.

Tenax stays labelled "not for production until Blood is".

The details are in [testing.md](../testing.md#the-default-method) and [architecture.md](../architecture.md#packages).

### Consequences

* Good, because the design lets the same engine code run against a simulated store, network and clock.
* Good, because some mistakes in handling transactions do not compile.
* Bad, because Blood is *pre-alpha*, a very early state. A weekly release may break code.
* Bad, because Blood's *ownership checker*, the part of the compiler that checks how values are shared and changed, accepts some unsafe
  programs, and a compiler bug can look like a bug of the engine.
* Bad, because nobody has audited Blood's cryptography and TLS, the encryption of connections.
* Bad, because in Blood 0.0.22 every waiting task holds an operating system thread, and a process stops at a few hundred of them
  ([ADR-0001](0001-fdb-callbacks.md)).
* Bad, because in Blood 0.0.22 simulated nodes only take turns in the interpreter, which is limited and cannot call C
  ([ADR-0003](0003-simulation-speed.md)).

### Confirmation

Milestone P, a prototype, ended only when its four risk questions were answered with evidence. They asked whether Blood can do what Tenax
needs from it at the riskiest places ([the prototype](../choices.md#a-throwaway-prototype)).

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [weekly Blood upgrade](../choices.md#weekly-blood-upgrade) on Blood's versions, and [Blood's gaps](../choices.md#bloods-gaps) on what we do when Blood
blocks us. Switching to Rust was turned down there.

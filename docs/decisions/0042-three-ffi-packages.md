---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0042: Let only three packages call C code

## Context and problem

Only two packages could call C through *FFI* (foreign function interface): one for the parser and one for the FoundationDB client
([two packages with C code](../choices.md#c-code-in-two-packages)). Running Tenax inside FoundationDB's simulator needs C code too
([ADR-0004](0004-fdbserver-simulator-bridge.md)). The prototype put this bridge into the client's package, and that did not work well. Where
does the bridge go?

## Considered options

* **A third package** that may call C, for the bridge alone
* **The bridge inside the package of the FoundationDB client,** so that two packages stay

## Decision

We chose **a third package, `tenax-fdb-sim`**, because the bridge and the FoundationDB client do not fit into one package:

* `blood test` keeps the functions that a package offers to C for every FFI package that a test depends on. Tests did not link, because only
  the simulator's library defines what those functions call.
* Blood builds no *static library* (compiled code to be linked into another program) from a package that links a C library. The SQL node
  needs that C library, and the simulator needs the static library.

So only `tenax-parser-ffi`, `tenax-fdb-ffi` and `tenax-fdb-sim` may declare FFI. The third one is planned for Milestone 10. No program and
no other package may depend on it.

The details are in [architecture.md](../architecture.md#packages).

### Consequences

* Good, because the client's package needs neither stand-in functions for the simulator nor a second copy of itself without its C library.
* Good, because all other packages stay safe Blood.
* Bad, because there is one more package with C code to keep.
* Bad, because the new package may not be used by anything else, a rule that later changes have to respect.

## Pros and cons of the options

### The bridge inside the package of the FoundationDB client

* Good, because no third package needs to call C.
* Bad, because it needed stand-in functions that abort, and the simulator's library had to be built from a changed copy of the package.

## More information

The two problems are item 12 of [evidence/0004](evidence/0004-fdbserver-simulator-bridge.md).

Written down after the fact, in December 2026. The decision first appears in commit `4198176`.

Related: [two packages with C code](../choices.md#c-code-in-two-packages), which this record replaces, and [ADR-0004](0004-fdbserver-simulator-bridge.md) on the
simulator.

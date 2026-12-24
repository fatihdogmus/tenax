---
status: superseded by ADR-0064
date: 2026-12-24
decision-makers: owner
---

# ADR-0012: Let only two packages call C code

## Context and problem

Tenax needs two C libraries: `libpg_query`, PostgreSQL's parser, and `libfdb_c`, the client library of FoundationDB. Calling C from Blood is
done through *FFI* (foreign function interface). A package declares this in its *manifest*, the file that describes the package. Which
packages of Tenax may do so?

## Decision drivers

* Any other module must be usable in a test with simulated storage, network and clock, without changing the code that ships.

## Considered options

* **Only two packages,** one for each C library

No other options were written down.

## Decision

We chose **to let only `tenax-parser-ffi` and `tenax-fdb-ffi` declare FFI**, because every other package then stays safe Blood that states
what it needs from outside, so a test can supply it.

This also holds for the FoundationDB client that is planned to be written in Blood: it may not call C.

The details are in [architecture.md](../architecture.md#packages).

### Consequences

* Good, because C code and unsafe code are kept in two small places.
* Good, because the other packages can be tested with simulated storage, network and clock.
* Bad, because anything that needs C has to go into one of these two packages, also a workaround for a gap in Blood
  ([ADR-0011](0011-work-around-blood.md)).

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

It was replaced by [ADR-0064](0064-three-ffi-packages.md). The prototype showed that the bridge into FoundationDB's simulator and the
FoundationDB client do not fit into one package, so a third package may call C.

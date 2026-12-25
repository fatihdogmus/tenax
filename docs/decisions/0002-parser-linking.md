---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0002: Link `libpg_query` as an archive and convert its JSON tree by hand

## Context and problem

Tenax parses SQL with `libpg_query`, a C library that contains PostgreSQL's own parser ([ADR-0007](0007-postgresql-parser.md)). The library
can hand over the parsed statement as JSON or as Protobuf, a binary format for which Blood can generate the reading code. How do we build the
library into a Blood program, and how do we turn its result into Blood values?

## Decision drivers

* No clause of a statement may be dropped silently. Leaving one out would mean running a different statement.
* No unsafe code outside the package that calls C.
* The library must be compiled with the settings it is written for.

## Considered options

For building:

* **An archive** made by the library's own Makefile
* **Blood compiles the C files itself**, through `c_sources`

For the result:

* **Read the JSON tree** and convert it by hand
* **Use the Protobuf reader** that Blood generates

## Decision

We chose **the archive and the JSON tree, converted by hand**, because both work today without known errors. In the converter every kind of
node lists the fields it accepts. Anything else is an error that names the construct.

The details are in [postgres-compatibility.md](../postgres-compatibility.md) and [pkg/parser-ffi/README.md](../../pkg/parser-ffi/README.md).

### Consequences

* Good, because parsing and converting a short statement took about 0.02 ms.
* Good, because an unsupported clause can never be ignored by accident.
* Bad, because the converter is written by hand for every kind of statement we support.
* Bad, because `libpg_query` returns only the message and position of an error. It drops the error code, detail, hint and notices, so we have
  to patch it or add C code ([ADR-0029](0029-exact-errors.md)).
* Bad, because Blood's interpreter cannot call C. Simulated tests cannot parse SQL text and start from parsed trees.
* Bad, because every checkout has to build the archive once.

### Confirmation

Tests in `parser-ffi` parse correct and wrong statements. Every Blood upgrade tries the generated Protobuf reader again.

## Pros and cons of the options

### Blood compiles the C files

* Good, because no separate build step is needed.
* Bad, because Blood refuses the compiler flag `-fwrapv`, which the library's code relies on.

### The generated Protobuf reader

* Good, because typed, generated messages would fit better than JSON.
* Bad, because it overflows the stack on ordinary statements: `SELECT 1+1+1` crashed a development build.
* Bad, because it was several times slower on a small statement.

## More information

All measurements, a small program that shows the crash, and how to repeat them: [evidence/0002](evidence/0002-parser-linking.md). Its text
first appeared in commit `2c4d284`. It was put into this form in December 2026, and the decision did not change.

Look at this record again when the crash is fixed in Blood.

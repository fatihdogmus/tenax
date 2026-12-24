# PostgreSQL compatibility

How Tenax gets PostgreSQL's syntax, catalog, collations and errors right. How compatibility is measured is in [testing.md](testing.md).

## The parser

Records: [ADR-0015](decisions/0015-postgresql-parser.md), [ADR-0002](decisions/0002-parser-linking.md)

Parse SQL via `tenax-parser-ffi` wrapping `libpg_query` (PostgreSQL 18), which is PostgreSQL's own parser as a C library. Accept the isolated C dependency to eliminate grammar drift, syntax-error mismatch, and parser maintenance.

Link it as an archive built by its own Makefile, and convert its JSON tree by hand: every node lists the fields it accepts, so an unsupported clause is an error and never dropped silently. Do not use Blood's generated Protobuf decoder until it stops overflowing the stack on ordinary queries.

## Types, functions and operators

Record: [ADR-0016](decisions/0016-postgresql-catalog-data.md)

At build time, ingest `src/include/catalog/*.dat` from the pinned PostgreSQL 18 source (types, functions, operators, casts, aggregates, operator classes) to bootstrap `pg_catalog` and drive `tenax-binder`. Register Blood built-in implementations by PostgreSQL OID. Calling an unimplemented OID must raise a clear `FEATURE_NOT_SUPPORTED` (`0A000`) error naming the OID, never a silent wrong result.

## Versions

Records: [ADR-0065](decisions/0065-postgresql-18-6.md), [ADR-0018](decisions/0018-foundationdb-8.md), [ADR-0019](decisions/0019-exact-pins.md)

One pair of versions is used everywhere:

* **PostgreSQL 18.6**, the version whose grammar `libpg_query` 18.1.0 carries, across catalog `.dat` files, regression suite, `psql` client, oracle container, and reported `server_version`. Move to a newer 18.x only together with `libpg_query`. Stay on 18 through v1.0; PostgreSQL 19 is released, but `libpg_query` has no release for it yet.
* **FoundationDB 8.0.1+ (API version 800)** across `tenax-fdb-ffi`, `tenax-fdb-wire`, Docker Compose clusters, and Phase 2 `fdbserver` simulation. Apple marks 8.0.0 and 8.0.1 as pre-releases (the newest release not marked so is 7.4.8), so take 8.0.x patch releases as they appear, and require an 8.0.x that is no longer a pre-release for v1.0 certification.

The exact pins are in [VERSIONS.md](VERSIONS.md).

## Collations

Record: [ADR-0039](decisions/0039-collations.md)

Phase 1 supports `C`/`POSIX` byte-order collation only. Phase 3 adds full ICU collation support by encoding ICU collation sort keys into the [order-preserving key codec](storage.md#key-and-row-encoding) for indexed text columns and using ICU comparison in sort/comparison operators.

## Errors

Record: [ADR-0040](decisions/0040-exact-errors.md)

Centralize all error constructors in `tenax-types`/`tenax-wire`, copying exact message templates, `DETAIL`, `HINT`, cursor positions, and 5-character SQLSTATE codes from the pinned PostgreSQL 18 source.

`libpg_query` returns only the message and cursor position of a parse error; it drops the SQLSTATE, `DETAIL`, `HINT` and notices. `tenax-parser-ffi` must recover them with a small patch or C code that calls the parser's internals.

## Sources

* `libpg_query` (PostgreSQL 18 Parser): https://github.com/pganalyze/libpg_query

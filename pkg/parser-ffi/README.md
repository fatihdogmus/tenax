# tenax-parser-ffi

PostgreSQL 18's own parser, through [libpg_query](https://github.com/pganalyze/libpg_query) 18.1.0.
SQL text goes in, the parse tree comes out as JSON, with one fingerprint for each statement. A few operating system
calls live here too, declared in `os_calls.blood` with no C code of ours. The only C code is `shim.c`, around
libpg_query.

- `shim.c` keeps its struct of pointers on the C side and copies its bytes into buffers that Blood owns. No C memory
  or pointer leaves this package.
- `shim.c` does not call `pg_query_parse`, because that drops the SQLSTATE, `DETAIL` and `HINT` of an error. It does the
  same work with the library's own functions and keeps PostgreSQL's `ErrorData`, so it includes the library's internal
  headers.
- The JSON follows the messages in libpg_query's `protobuf/pg_query.proto` and leaves out default values.
- The `Libpg` service is shareable, because libpg_query keeps its state per thread.
- `SqlParser` is what the rest of Tenax asks for. A test can replace it, because Blood's interpreter cannot call C. It is
  here and not in `tenax-parser`, because Blood lets a package without `ffi` provide such a layer only from a dependency.
- A query with a NUL byte is refused, because C would silently stop there.
- `tenax_pg_parse` returns `NULL` only when out of memory.
- `tenax_pg_parse` sets `standard_conforming_strings`, `escape_string_warning` and `backslash_quote` before every parse,
  so that no parse sees what an earlier one left behind.
- The parser's warnings are taken through `emit_log_hook`, which also keeps the library from printing them. They are
  returned also when the parse fails.
- An error's `cursor` counts characters from 1, as PostgreSQL does. It is 0 if there is no position.
- A fingerprint is libpg_query's hash of one statement's tree. It is made from the same tree as the JSON, so the text is
  parsed once.
- Constants and positions do not change a fingerprint. Equal items in some lists count once, so `select 1, 2` and
  `select 1` have the same one. It groups statements and must not be used to tell two statements apart.
- The fingerprint code does not call `check_stack_depth()`. It stops at 100 nodes deep, which bounds the stack it
  needs. Two statements that differ only below that have the same fingerprint.
- The operating system calls (`setsockopt`, `getrlimit`, `setrlimit`, and `getsockopt` for the tests) are here because
  Blood gives raw system calls only to a package that declares `ffi`, and
  [ADR-0042](../../docs/decisions/0042-three-ffi-packages.md) allows no further one.
- The calls are written for Linux. `TCP_KEEPIDLE` and `TCP_USER_TIMEOUT` do not exist on every system.
- The constants in `os_calls.blood` come from the kernel's headers, which x86_64 and arm64 share: `SO_KEEPALIVE` and
  `RLIMIT_NOFILE` from `asm-generic`, the `TCP_*` numbers from `linux/tcp.h`. `struct rlimit` holds two 64-bit numbers
  on both.

Build the library once before you build or test anything. Run this in `pkg/parser-ffi/`. It needs
`curl`, `make` and Clang.

```sh
curl --fail --location --output libpg_query-18.1.0.tar.gz \
  https://github.com/pganalyze/libpg_query/archive/refs/tags/18.1.0.tar.gz
sha256sum --check libpg_query.sha256
mkdir libpg_query
tar --extract --gzip --file libpg_query-18.1.0.tar.gz --directory libpg_query --strip-components=1
make --directory libpg_query --jobs="$(nproc)" build
```

It uses the library's own Makefile, which sets `-fwrapv`, a flag that the code needs
([ADR-0002](../../docs/decisions/0002-parser-linking.md)). Git ignores the result.

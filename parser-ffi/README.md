# tenax-parser-ffi

PostgreSQL 18's own parser, through [libpg_query](https://github.com/pganalyze/libpg_query) 18.1.0.
SQL text goes in, the parse tree comes out as JSON. The only C code is `shim.c`.

- `shim.c` keeps libpg_query's struct of pointers on the C side and copies its bytes into buffers that Blood owns. No C memory
  or pointer leaves this package.
- The JSON follows the messages in libpg_query's `protobuf/pg_query.proto` and leaves out default values.
- The `Libpg` service is shareable, because libpg_query keeps its state per thread.
- A query with a NUL byte is refused, because C would silently stop there.
- `tenax_pg_parse` returns `NULL` only when out of memory.
- An error's `cursor` counts characters from 1, as PostgreSQL does. It is 0 if there is no position.

Build the library once before you build or test anything. Run this in `parser-ffi/`. It needs
`curl`, `make` and Clang.

```sh
curl --fail --location --output libpg_query-18.1.0.tar.gz \
  https://github.com/pganalyze/libpg_query/archive/refs/tags/18.1.0.tar.gz
sha256sum --check libpg_query.sha256
mkdir libpg_query
tar --extract --gzip --file libpg_query-18.1.0.tar.gz --directory libpg_query --strip-components=1
make --directory libpg_query --jobs="$(nproc)" build
```

It uses the library's own Makefile, because Blood cannot pass `-fwrapv`, which the code needs
([ADR-0002](../docs/decisions/0002-parser-linking.md)). Git ignores the result.

# tenax-parser-ffi

PostgreSQL 18's own parser, through [libpg_query](https://github.com/pganalyze/libpg_query) 18.1.0.
SQL text goes in, the parse tree comes out as JSON. The only C code is `shim.c`.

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
(`docs/decisions/0002-parser-linking.md`). Git ignores the result.

# ADR 0002: Linking libpg_query and converting its parse tree

> Evidence behind [ADR-0002](../0002-parser-linking.md), as written at the time. Numbers such as D12 are explained in
> [the table of old numbers](../README.md#the-old-numbers-d1-to-d18).

Status: accepted (prototype finding)

The code is in the Git history at commit `2c4d284`, in `prototype/`.

## Context

Milestone P asks: can `libpg_query` 18.1.0 be built and linked through a Blood package, and can its
parse tree be converted without unsafe code outside the FFI package? The prototype answers with two
packages in `prototype/`:

- `parser_ffi` declares `ffi`. SQL text goes in; an owned copy of the parse tree comes out, or
  PostgreSQL's error message and cursor position. A small C file (`shim.c`) keeps libpg_query's
  structs on the C side, so the package needs no `std.Unsafe` either.
- `sql` is pure Blood. It turns the tree into `engine.ast` statements and refuses everything else,
  naming the construct.

**The answer is yes to both**, with limits listed below. The largest one: Blood's generated Protobuf
decoder for `pg_query.proto` crashes on ordinary queries, so the prototype reads libpg_query's JSON.

## Evidence

Toolchain: Blood 0.0.22, Clang 21, `libpg_query` 18.1.0 (PostgreSQL 18.6). Machine: Linux x86-64,
32 CPUs, shared with other work. Timings come from single runs on that machine.

### Measured

**Building and linking**

- `make build` in the extracted tarball gives `libpg_query.a` (34 MB, with debug information).
  `make -j8 build` took 20 s wall, 110 s CPU.
- Blood rejects a `Link` path that leaves its package: `'../third_party/libpg_query' is not allowed
  in 'include_dirs'`. A symlink inside the package is refused too: `is a symbolic link, and a load
  reads only a package's own regular files`. So the archive and three headers are copied into
  `parser_ffi/third_party/`.
- Blood relinks when the archive changes (checked by replacing it with a file that cannot link).
- Because the archive is larger than 16 MiB, Blood reports `test verdict cache disabled for sql`.
- A dependent that provides the C service needs `allow_ffi: true` on its `Dep`. Without it the test
  is refused with `service_wiring`.
- A helper function cannot `provide` an `extern service`; only `main` and tests can. So the safe API
  is `parse(sql) needs { parser_ffi.Libpg }`, and every caller carries that `needs`.

**Compiling the C sources with `c_sources` instead**

- It works for 96 library files plus the shim, listed one by one, with the sources inside the
  package. A cold `blood test` of the package took 14 s wall, 31 s user CPU. A parse took
  13.5–16.4 µs in a release build, the same range as with the archive.
- `c_flags: ["-fwrapv"]` is refused. libpg_query's Makefile compiles with `-fwrapv`, so this build
  leaves out a flag the code is written for. The tests of `parser_ffi` passed anyway; that does not
  show the build is correct.

**Behaviour** (tests in `parser_ffi/` and `sql/`)

- 60,000 parses under `std.tasks.PoolTasks` (width 32, up to 32 in flight), a third of them syntax
  errors: every result was exact.
- libpg_query allocates one `pthread` key on each thread that parses and never deletes it. Over
  1,000 successive pools the keys did not grow past the first 32 workers, so Blood reuses its
  threads.
- Deep input is an error, not a crash, on the main thread and on pool threads: an expression with
  1,000,000 operators gives `stack depth limit exceeded`; 200,000 levels of `UNION`, `NOT`,
  parentheses, `ARRAY`, sub-selects and casts all gave errors.
- Integers: PostgreSQL sends every number that does not fit `int32` as a `Float` node holding the
  source text, including forms such as `-2147483648`, `0x100000000` and `3_000_000_000`. All convert;
  anything outside `bigint` is refused.
- The tree omits default values. `0`, `''` and `false` are missing fields, so `ONLY t` shows only as
  a missing `inh`. `SELECT FROM t` has no target list and would look like `SELECT *` if not checked.

**Time**, release build, microseconds per call, 30 rounds of 2,000 calls, min / median / max:

| Statement | Parse only | Parse and convert |
|---|---|---|
| `CREATE TABLE users (id bigint PRIMARY KEY, name text)` | 13.3 / 16.0 / 18.4 | 19.3 / 21.6 / 27.4 |
| `INSERT INTO users (id, name) VALUES (1, 'Ada Lovelace')` | 13.4 / 15.2 / 19.3 | 17.6 / 18.7 / 20.8 |
| `SELECT name FROM users WHERE id = 1` | 11.9 / 13.8 / 18.3 | 16.2 / 19.2 / 23.8 |

**Memory**: resident size was 3816 KiB after 10,000 warm-up parses and still 3816 KiB after 100,000,
200,000 and 300,000 more, a third of them syntax errors, on one thread. As a control, the same test
with the `free` call removed grew from 7880 KiB to 134444 KiB.

**Interpreter**: `blood test --engine vm` cannot call C. Every test that reaches libpg_query is
refused with `host effects require native execution`. The tests of `sql.convert`, which take bytes,
run and pass.

**Protobuf with Blood's own generator** (`apps/bproto`, built from the v0.0.22 source)

- It accepts the whole of `pg_query.proto` and writes one file of 33,532 lines (1.35 MB) in 0.01 s.
- `blood check` on that file and `pkg/proto` passes: 27 s wall, 134 s CPU, 1.9 GB peak memory.
- The first `blood test --release` using it took 26 min wall and 4.4 GB. With cached objects, about
  35 s.
- It decodes a real tree correctly when the tree is very small.
- **It overflows the stack on nesting that ordinary SQL has.** With an 8 MiB stack, a dev build
  decodes the tree of `SELECT 1+1` and crashes on `SELECT 1+1+1`; a release build decodes
  `SELECT 1+1+1+1` and crashes with one addition more. The crash is
  `SIGSEGV ... possible stack overflow` in the generated `merge_reader` functions. The decoder's own
  limit (`max_depth`, 100) is never reached.
- Decoding the 103-byte tree of `SELECT name FROM users WHERE id = 1` takes about 92 µs in release
  and 170 µs in dev, several times the whole JSON parse and conversion.

Reproducer for the crash, with no C involved. In a copy of the Blood repository at tag `v0.0.22`,
generate the code (`<proto-dir>` is libpg_query's `protobuf/`):

```sh
blood run bproto.main -- generate --proto-path <proto-dir> --out <out-dir> pg_query.proto
```

Then make a workspace with a copy of the repository's `pkg/proto` and a package `pg_query`
(`deps: [Dep { name: "proto" }]`) holding the generated file and this test file. In a dev build
`nested 03` passes and the others crash. With `--release`, 03 to 05 pass and 06 crashes. In a dev
build, `prlimit --stack=unlimited blood test pg_query -k nested` passes all of them.

```blood
/// `payload` as the message field `number`.
fn wrap(number: proto.FieldNumber, payload: [u8]) -> Vec<u8> {
    let w = proto.Writer.new()
    w.message(number, payload)
    w.finish()
}

/// Decodes a `ParseResult` holding `levels` `A_Expr` nodes, each the left side of the next.
fn decoded(levels: u64) -> u64 fails { proto.Error } {
    let node: Vec<u8> = []
    for _ in 0..levels {
        let expr = wrap(3, node.view_of())
        node = wrap(69, expr.view_of())
    }
    let statement = wrap(1, node.view_of())
    let tree = wrap(2, statement.view_of())
    pg_query.ParseResult.decode(tree.view_of(), proto.Options {})?.stmts.len()
}

test "nested 03" { assert decoded(3)? == 1 }
test "nested 04" { assert decoded(4)? == 1 }
test "nested 05" { assert decoded(5)? == 1 }
test "nested 06" { assert decoded(6)? == 1 }
```

### Read in source

libpg_query 18.1.0:

- `src/pg_query_internal.h:9` defines `DEBUG`, which compiles out the redirection of the process's
  `stderr` in `src/pg_query_parse.c:23-41` and `:108-113`. That redirection would not be safe with
  threads. `nm -u` on the built object shows no `dup2` or `pipe`.
- `src/pg_query.c:33` and `:46-58`: parser state is per thread, set up on first use; the thread's
  memory is freed by a `pthread` key destructor.
- `src/pg_query.c:217-250`: the stack depth limit is set per call from the thread's remaining stack,
  at most 2 MB.
- `pg_query.h:11-18` and `src/pg_query_parse.c:95-101`: an error carries message, function, file,
  line and cursor position. **There is no SQLSTATE, detail or hint.** The grammar raises more codes
  than `42601`, for example `0A000` (`src/postgres/src_backend_parser_gram.c:32882`).
- `src/postgres/src_backend_parser_scansup.c:108` raises a `NOTICE` when it truncates a long
  identifier. The result has no field for notices (`pg_query.h:50-54`).
- `src/pg_query_outfuncs_json.c:36-95`: zero, `false` and empty strings are left out.
- `Makefile:42`: `-fno-strict-aliasing -fwrapv`.

Blood v0.0.22:

- `compiler/drive_core/workspace/manifest/parse.blood:536-540`: `Link` paths are relative, with no
  `..`. `:487-498`: the allowed `c_flags`, without `-fwrapv`.
- `std/json/doc.blood:199-207`: `Doc` takes a `max_depth`, 128 by default
  (`std/json/dom.blood:137`). The converter raises it.

### Not known

- Why the generated decoder's stack frames are so large. Frame sizes were not measured.
- What stack a hand-written recursive converter for the full grammar uses.
- Conversion time for large statements.
- Which optimisation level Blood gives `c_sources`.
- Whether a Blood layer can stand in for the `extern service` in a simulation.
- Behaviour when libpg_query runs out of memory, and behaviour on arm64.
- The concurrency test is a stress test. No race detector was run.

## Recommendation

1. Keep libpg_query as a prebuilt archive made by its own Makefile, inside the FFI package. Do not
   compile it through `c_sources` while `-fwrapv` cannot be passed.
2. For Milestone 3, read the JSON tree with `std.json.Doc` and write the converter by hand, as the
   prototype does: each node lists the fields it accepts, so a clause is never dropped silently. A
   converter for expressions will recurse, so give it a depth limit of its own and report
   PostgreSQL's `stack depth limit exceeded`.
3. Do not use the generated Protobuf decoder until the reproducer above passes. Try it again on each
   toolchain upgrade; typed, generated messages would be the better fit if it did.
4. In Milestone 0, put a Blood service between the server and `parser_ffi`, so that code under test
   does not name the C service.

## Consequences

- **Simulation cannot parse SQL.** Multi-node DST runs on the interpreter (D12, [testing.md](../../testing.md)), which cannot
  call libpg_query. A simulated workload has to start from ASTs, or from trees parsed natively
  beforehand and passed to `convert`. SQL text generated during a simulation cannot be parsed.
- **Error fidelity (D13, [postgres-compatibility.md](../../postgres-compatibility.md)) needs more than
  libpg_query's API.** SQLSTATE, detail, hint and notices
  are dropped before the result is returned. This needs a patch to libpg_query or a larger C file
  that calls its internals. Neither was tried.
- **`allow_ffi` spreads.** [architecture.md](../../architecture.md#packages) says it is set only on a `Dep` or `Grant` for an FFI
  package. Every package whose tests or `main` provide the C service needs such a `Dep`. Blood's
  `service_wiring` hint also asks for it "on every `Dep` that leads to this package", which would
  include indirect ones. The indirect case was not tested.
- **Version pin.** libpg_query 18.1.0 carries the PostgreSQL 18.6 grammar, so the oracle (D3)
  should be 18.6 for syntax comparisons.
- **Licences.** libpg_query is BSD-3-Clause and carries PostgreSQL code under the PostgreSQL License;
  it also bundles upb (BSD-3-Clause), utf8_range (MIT) and xxHash (BSD-2-Clause). No code of theirs
  is in this repository. A distributed binary that links them must carry their notices.

## Reproduce

Run from `prototype/`. Needs Blood 0.0.22, Clang, `make`, `curl`.

```sh
mkdir -p third_party/libpg_query parser_ffi/third_party/libpg_query
curl -fsSL -o third_party/libpg_query-18.1.0.tar.gz \
  https://github.com/pganalyze/libpg_query/archive/refs/tags/18.1.0.tar.gz
sha256sum third_party/libpg_query-18.1.0.tar.gz
# 2d3486cf6a9d3955b53e66235db39d62b54216c820cd392ab66dc842c5b1316d (tag commit c1546e7e97edc93fe8474d7a59881e91fbf48cfc)
tar -xzf third_party/libpg_query-18.1.0.tar.gz -C third_party/libpg_query --strip-components=1
make -C third_party/libpg_query -j8 build
cp third_party/libpg_query/libpg_query.a third_party/libpg_query/pg_query.h \
  third_party/libpg_query/postgres_deparse.h third_party/libpg_query/pg_query_scan_tokens.h \
  parser_ffi/third_party/libpg_query/
blood test parser_ffi sql
blood test sql -k measure --release --show-output   # timings and memory
blood test parser_ffi sql --engine vm               # expected: only the byte-only tests run
```

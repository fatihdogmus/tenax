# Problems with Blood

Every problem with the Blood language, its compiler, library or tools that cost us time or changed our design. The list tells us what to report, and which
workarounds can go after an [upgrade](choices.md#weekly-blood-upgrade).

* **Write a problem down when you meet it,** in the same change as its workaround. Give the Blood version, what happened, what we do instead, and the smallest
  program that shows it. If you only suspect Blood, say so.
* **Report nothing without the owner's permission,** neither as an issue nor as a comment. Put the problem under [Not reported](#not-reported), and ask.
* **A security problem never goes into this file,** because the repository is public. Tell the owner directly.
* Before asking, look in Blood's [issues](https://github.com/anomalyco/blood/issues) for the same problem, and note its number here.
* After each upgrade of Blood, try every entry again. Remove an entry when the problem and our workaround are gone.

## Not reported

| Problem | Found with | What we do instead |
|---|---|---|
| `std.sys.IoKind` has no variant for a connection that was reset, so a program has to compare the code of the operating system | 0.0.22 | `is_reset` in `testkit/wire_net.blood` compares `.Other { code }` with `std.os.ECONNRESET` |
| `blood test` remembers no result for a package that links a C library of more than 16 MiB, so its tests run every time. It says `test verdict cache disabled ... file exceeds 16777216 byte limit`. Any package shows it whose `Ffi` links such an archive and that has one test | 0.0.22, with the 33 MB of `libpg_query.a` | Nothing. It costs some seconds in each run of the tests of `tenax-server` and `tenax-testkit` |
| The library has no call for TCP keepalive times or `TCP_USER_TIMEOUT`, and none that raises the limit of open files. `std.sys.Net` can only switch keepalive on | 0.0.22 | Four small functions in `parser-ffi/shim.c`, behind the service `OsCalls` |
| `blood lint --fix` changes nothing at all as soon as it has a proposal for a package in `.blood/pkgs`: `cannot edit .blood/pkgs/.../x509.blood (is inside a hidden directory); nothing was changed`. Any workspace shows it that depends on Blood's `verify` package | 0.0.22 | Fix by hand what `blood lint` shows |
| After definitions were removed, `blood test server` sometimes refuses to run: `cannot locate retired K2 definitions without the accepted checkout catalog`. We have no small program that shows it | 0.0.22 | Run `blood test` once without a target |
| `blood test wire settings server` ran for more than ten minutes on several cores and printed nothing, while `server` called `priv` methods of another file. `blood check server` names the mistake at once, and so does `blood test` in a small program. We have none that hangs | 0.0.22 | Run `blood check` before `blood test`, and give long test runs a time limit |
| `blood check` demands a copy that `blood lint` forbids. For a `@derive(Copy)` struct that holds a view, `out.push(pieces[at])` is refused with `convention_mismatch: ... write move on it, or .clone() it`, and `out.push(pieces[at].clone())` gets the warning `redundant_self_copy`, which fails the lint. Shown by `@derive(Copy) pub struct Piece { pub number: u16  pub value: [u8] }` and `pub fn with_twice(pieces: [Piece], at: u64) -> Vec<Piece> from { pieces } { let out = pieces.to_vec()  out.push(pieces[at])  out }` | 0.0.22 | Write the struct anew, field by field, or copy the whole `Vec` |
| A view into a struct inside an `Option` cannot be returned, although the caller lends the `Option`: `view_escapes: ... borrows edge here`. A view into a `Vec` inside an `Option`, or into the same struct without the `Option`, can. Shown by `pub struct Edge { pub bytes: Option<Vec<u8>> }`, `pub fn of_bytes(found: Option<Vec<u8>>) -> [u8] from { found } { if found is .Some(bytes) { bytes } else { [] } }` and `pub fn of_optional_edge(found: Option<Edge>) -> [u8] from { found } { if found is .Some(edge) { of_bytes(edge.bytes) } else { [] } }` | 0.0.22 | A field that says whether the struct counts, instead of an `Option` around it (`LayoutEdge` in `storage/layout_scan_tests.blood`) |

## Reported

| Problem | Report | What we do instead |
|---|---|---|
| A build or test after an edit can use old code, for example after two calls changed places, and a test then passes that should fail. We met it after adding a variant to an `enum`: the program's help named it, and its parser refused it. We suspect the same cause. Deleting `.blood` does not help | [#2519](https://github.com/anomalyco/blood/issues/2519), reported by others and closed on 24 December 2026, after 0.0.22 | Before you trust a result that matters, run it with `BLOOD_QUERY_V2_COLD=1`. CI starts with empty caches |
| A `bt1_` token does not repeat a failure that depends on the order of tasks | [#4429](https://github.com/anomalyco/blood/issues/4429) | The tape orders all events ([ADR-0063](decisions/0063-the-tape-orders-the-simulation.md)) |
| A waiting task holds an operating system thread, also when it waits on a socket. At 512 threads a server stops answering | [Our comment on #1881](https://github.com/anomalyco/blood/issues/1881#issuecomment-8037316889) | A few tasks watch the idle connections ([ADR-0001](decisions/0001-fdb-callbacks.md)) |
| The interpreter refuses a test after 64 MiB of allocations in total, also if the memory was freed | [#4050](https://github.com/anomalyco/blood/issues/4050) | Many short simulation seeds ([ADR-0003](decisions/0003-simulation-speed.md)) |
| `--emit staticlib` is refused for a package that links C libraries | [#4051](https://github.com/anomalyco/blood/issues/4051) | Load Tenax into the simulator as a shared library ([ADR-0004](decisions/0004-fdbserver-simulator-bridge.md)) |
| Blood refuses the C compiler flag `-fwrapv`, which the code of `libpg_query` relies on. Without it, C code can give other results in a release build than in a dev build | [#4633](https://github.com/anomalyco/blood/issues/4633) | Build the library with its own Makefile and link the archive ([parser-ffi](../parser-ffi/README.md)) |
| `for slot in slots` is refused with `LenderKilled` if the loop passes a field of `slot` to a function together with a `mut` value that holds a view, such as `std.bytes.Reader` | Probably [#3567](https://github.com/anomalyco/blood/issues/3567), reported by others | Loop over an index |
| `blood show --callers` takes about six minutes in a large workspace | [#4057](https://github.com/anomalyco/blood/issues/4057) | Search with `grep` |

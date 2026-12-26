# Problems with Blood

Problems with the Blood language, its compiler, library or tools that made us write a workaround. The list says which workarounds can go after an
[upgrade](choices.md#weekly-blood-upgrade).

* **Write a problem down when you add a workaround,** in the same change: the problem in a sentence or two, the issue, and where our workaround is.
* **Report nothing without the owner's permission,** neither as an issue nor as a comment. Look in Blood's
  [issues](https://github.com/anomalyco/blood/issues) first. If it is not there, put it under [Not reported](#not-reported) with the smallest program that shows
  it, and ask.
* **A security problem never goes into this file,** because the repository is public. Tell the owner directly.
* **Others have met many more.** If Blood surprises you and it is not below, look at the [notes of blood_sql](https://github.com/pauldix/blood_sql/blob/main/docs/blood-notes.md),
  a large SQL engine in Blood: refused programs, slow checks and fast loops, each with a way out. They began with 0.0.21, so try a note on our version before you rely on it.
* **Do not follow the issues here.** Whether one is open or fixed stands in the issue. Try the entries again when Blood is upgraded, and remove an entry
  together with its workaround.

## Not reported

Nothing.

## Reported

| Problem | Issue | What we do instead |
|---|---|---|
| Packages vanish from the cache of the user, and `blood` refuses to run: once the cache is larger than 10 GiB, a build removes packages that are in use. Several checkouts reach that soon | [#3857](https://github.com/anomalyco/blood/issues/3857) | `blood pkg fetch` brings them back. `BLOOD_CACHE_MAX_GB=0` keeps a build from removing anything |
| Code outside `std` cannot run a piece of work under a `CancelSource`, so a task cannot stop the work of another one | [#6205](https://github.com/anomalyco/blood/issues/6205) | `storage.Interrupts` in `pkg/storage/kv/interrupts.blood` is a table that another task writes to. Every wait of a store that can be interrupted ends after at most 20 ms to look into it |
| `syntax.lex_line` takes text inside a string for a comment, after a quote inside `${ }` or in a string over several lines | [#5498](https://github.com/anomalyco/blood/issues/5498) | `literal_end` and `hole_end` in `testkit/comments_tests.blood` find where a string ends |
| `test_caps` does not count in a helper function of a test, so a capability that only the helper needs lands in `caps`, and in the `Dep` of every package above | [#5499](https://github.com/anomalyco/blood/issues/5499) | `.Clock` stands in the `caps` of `storage`, `txn` and `fdb-ffi`, and in the `Dep`s on them |
| A layer of a `shareable service` cannot take a `linear struct`, even if all it holds is a `Shared` over a `Mutex`: `layer_service_mismatch`. Without the word `linear` the same struct is accepted | [#971](https://github.com/anomalyco/blood/issues/971) | `storage.Interrupts`, `catalog.Catalog`, `catalog.CatalogCache` and `server.OpenDatabases` are plain structs. They still have to be released, because `Shared` is linear itself |
| A `linear struct` that an `if` or `match` chooses cannot be lent to a function: `LinearAtExit`, in a loop `FillOccupied` | [#5305](https://github.com/anomalyco/blood/issues/5305) | Call the function in each branch, or keep the values in a `Vec.new_linear` (`txn_run` in `testkit/store/txn_orders.blood`) |
| A build or test after an edit can use old code, so a test passes that should fail | [#2519](https://github.com/anomalyco/blood/issues/2519) | Run what matters with `BLOOD_QUERY_V2_COLD=1`. CI starts with empty caches |
| A `bt1_` token does not repeat a failure that depends on the order of tasks | [#4429](https://github.com/anomalyco/blood/issues/4429) | The tape orders all events ([ADR-0063](decisions/0063-the-tape-orders-the-simulation.md)) |
| A waiting task holds an operating system thread, also when it waits on a socket. At 512 threads a server stops answering | [#1881](https://github.com/anomalyco/blood/issues/1881) | A few tasks watch the idle connections ([ADR-0001](decisions/0001-fdb-callbacks.md)) |
| The interpreter refuses a test after 64 MiB of allocations in total, also if the memory was freed | [#4050](https://github.com/anomalyco/blood/issues/4050) | Many short simulation seeds ([ADR-0003](decisions/0003-simulation-speed.md)) |
| In the interpreter, `std.tasks.scope_cancelled()` is always `false`, as its documentation says | None needed | The test of `SimKvStore` in a cancelled scope runs only natively (`pkg/storage/sim/sim_store_tests.blood`) |
| `--emit staticlib` is refused for a package that links C libraries | [#4051](https://github.com/anomalyco/blood/issues/4051) | Load Tenax into the simulator as a shared library ([ADR-0004](decisions/0004-fdbserver-simulator-bridge.md)) |
| Blood refuses the C compiler flag `-fwrapv`, which `libpg_query` relies on | [#4633](https://github.com/anomalyco/blood/issues/4633) | Build the library with its own Makefile and link the archive ([parser-ffi](../pkg/parser-ffi/README.md)) |
| All memory of a `std.mem.Arena` counts as one place. A `Vec` cannot take a second value that lies in it (`aliased_call_arguments`), a list in it cannot take values of another list that the same function made (`live_view`), and a function cannot return a list with values of its input (`view_escapes`) | [#3912](https://github.com/anomalyco/blood/issues/3912) for the `Vec`, [#3567](https://github.com/anomalyco/blood/issues/3567) for some of the later refusals | A batch of rows owns its memory and gives out values as views (`pkg/plan/batch/`) |
| `for slot in slots` is refused with `LenderKilled` if the loop passes a field of `slot` to a function together with a `mut` value that holds a view | [#3567](https://github.com/anomalyco/blood/issues/3567), probably | Loop over an index |
| A program cannot link a shared library by a path relative to the package | [#2149](https://github.com/anomalyco/blood/issues/2149) | `pkg/fdb-ffi/shim.c` opens `libfdb_c.so` with `dlopen`, and the caller gives the path |
| `blood test` runs for minutes and prints nothing if many tests reach a broken function or `const` | [#4711](https://github.com/anomalyco/blood/issues/4711) | Run `blood check` first, and give long test runs a time limit |
| `blood test TARGET` always refuses to run after a `blood check` that was stopped near its end: `cannot locate retired K2 definitions` | [#5311](https://github.com/anomalyco/blood/issues/5311) | Run `blood check` once without stopping it. If the code has errors, fix them first or delete `.blood` |
| `blood` keeps its results in `~/.cache/blood/v1/ws`, one directory for each checkout, and nothing deletes them | Known from its release notes | Whoever [removes a worktree](workflow.md#working-agreement) deletes its directory too |
| A cursor over a `[u8]` stays locked as long as a piece that its `mut` method returned is in use: `live_view`. Over a `view str` or a `view Vec<u8>` it is accepted | [#7056](https://github.com/anomalyco/blood/issues/7056) | Keep one copy of the cursor for each piece, and read the piece from its copy (`column_starts` in `pkg/executor/operators/scan.blood`) |
| A loop cannot keep a view of a text or a list inside an `Option`: `LenderKilled`. A struct inside it works | [#7057](https://github.com/anomalyco/blood/issues/7057) | Match in a small function that returns the view |
| `for name in names` refuses to collect what a function returns if that holds a view of `name`: `LenderKilled` | [#7058](https://github.com/anomalyco/blood/issues/7058) | Loop over an index |
| A workspace package can use another one that its `package.blood` does not list, and two packages may depend on each other | [#1601](https://github.com/anomalyco/blood/issues/1601), [#3093](https://github.com/anomalyco/blood/issues/3093) | [BloodArch](../bloodarch/README.md) compares the real uses with the lists |
| `std.sys.IoKind` has no variant for a connection that was reset | [#5300](https://github.com/anomalyco/blood/issues/5300) | `is_reset` in `testkit/wire_runner/wire_net.blood` compares the code of the operating system |
| `blood test` remembers no result for a package that links a C library of more than 16 MiB | [#3939](https://github.com/anomalyco/blood/issues/3939) | Nothing. It costs some seconds in each run |
| The library has no call for TCP keepalive times or `TCP_USER_TIMEOUT`, and none that raises the limit of open files | [#1274](https://github.com/anomalyco/blood/issues/1274), [#3755](https://github.com/anomalyco/blood/issues/3755) | `pkg/parser-ffi/os_calls.blood` declares the C library's calls itself |
| `blood check` demands a `.clone()` that `blood lint` forbids, when a `@derive(Copy)` struct that holds a view goes to a `move` parameter | [#1548](https://github.com/anomalyco/blood/issues/1548) | A `let` in between: `let piece: Piece = pieces[at]`, then `out.push(piece)` |
| A test can provide a layer that calls C from `test_deps` only if its own package has an `ffi` block. `allow_ffi: true` is enough only in `deps` | None needed, `docs/blood-defaults.md` of Blood says so | `tenax-parser-ffi` stands in the `deps` of `tenax-binder`, and `testkit/architecture_tests.blood` accepts this one entry by name. With `ffi: Ffi {}` the package itself could call C |
| A view of a part of `items[i]` cannot be kept in a loop, for example of the value inside an `Option`: `LenderKilled` | [#470](https://github.com/anomalyco/blood/issues/470) | A function takes the whole element and returns the view (`value_of_cell` in `pkg/catalog/store/catalog_tables.blood`) |
| Two `blood` commands at the same time in one checkout stop each other: `source was superseded by a newer owner` | [#3777](https://github.com/anomalyco/blood/issues/3777), [#3159](https://github.com/anomalyco/blood/issues/3159) | Run them one after the other |
| A view of what is inside an `Option` cannot be returned if it comes from a called function: `view_escapes` | [#789](https://github.com/anomalyco/blood/issues/789) | A field that says whether the value counts (`LayoutEdge` in `pkg/storage/layout/layout_scan_tests.blood`) |
| `blood build` refuses a function with `UseUninit` that starts a loop of `fork`s and then more, once all of them together capture about 64 values. The state of the layers around it counts too, so `blood check` and the tests pass and only the program fails | [#581](https://github.com/anomalyco/blood/issues/581) | `serve_live` in `pkg/server/live/live_server.blood` starts the loop of statement tasks last |
| `blood lint` calls a `needs` row unused that `blood check` demands, in a function that provides a layer itself | [#475](https://github.com/anomalyco/blood/issues/475) | Name the service of the layer and all that the layer needs, and ignore the advice (`store_run_simulated` in `testkit/store/store_run.blood`) |
| The package `time` has no public list of the changes of a time zone, and no public parser of POSIX strings such as `CET-1CEST,M3.5.0,M10.5.0/3` | [#6264](https://github.com/anomalyco/blood/issues/6264) | Tenax has its own reader in `pkg/types/zone/`. It stays even if Blood adds both, because PostgreSQL has rules of its own for loose zone strings, and for local times that are skipped or happen twice |

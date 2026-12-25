# Milestone 3.3: Types, Functions & Measurements

[Back to Milestone 3](milestone-3.md)

The widest part: many types and functions that hardly depend on each other, so several agents can work beside each other. The measurements come first, because they say what to build next.

* **Measurements first.** Join the audit with the scoreboard in `testkit`, so that every run also reports the [core statements](../testing.md#the-core-statements), per file and in total. Build the first four rules of [climbing with agents](../testing.md#climbing-with-agents) into `testkit` and CI: the ranked list of what to fix next, no statement goes backwards, nightly queries nobody has seen, and counting work instead of time.
* **The remaining Phase 1 types:** `float4`, `float8`, `numeric`, `bytea`, `date`, `time`, `timestamp`, `timestamptz`, `interval`, `uuid` and `reg*`, with their text and binary form, casts, operators and comparison. One rule, `usable_type` in `pkg/builtins`, refuses `date`, `time`, `timestamp` and `interval` until then. Before it goes, `DateStyle`, `IntervalStyle` and `TimeZone` of the session have to reach the code that reads and writes values, which now gets the start of the transaction but always UTC.
* **Time zones:** all names, abbreviations and past rules, which [the tests of dates and times need](../audit/tier-a-dependencies.md#hidden-needs-in-the-other-tier-a-tests).
* **Built-in functions** and operators of the core Tier A files, by PostgreSQL's OID. The [audit](../audit/regression-features.md#what-the-tier-a-tests-contain) lists them. An OID without an implementation stays a clear `0A000`.
* **Binder, completed:** overload resolution and implicit coercions for all these types, untyped literals, `IN`, `CASE`, and [constants that fail](../execution.md#expressions-that-can-fail).
* **`FROM` with more than one source, in its simplest form.** `boolean` lists two tables, `int8` uses `min` and `max` without groups and reads from `generate_series`, and all type tests read from `VALUES` and from functions such as `pg_input_error_info`. So this part has a plain nested loop, aggregates over a whole table, and functions and `VALUES` in `FROM`. The real joins and grouping are in [Milestone 5.2](milestone-5.2.md).

## Exit criteria

* [ ] The Tier A tests `boolean`, `int2`, `int4` and `int8` pass in order-aware mode.
* [ ] **Algebraic type PBT** passes for all Phase 1 types: reflexivity, symmetry, transitivity, and strict hash/equality coherence (`a = b ⇒ hash(a) == hash(b)`, including `1.0::numeric = 1.00::numeric`, `-0.0 = 0.0`, `char(n)` padding).
* [ ] **Wire text-vs-binary PBT** passes for all Phase 1 types against PostgreSQL 18.
* [ ] **`std.Tape`-shrunk differential expression fuzzing** against the PostgreSQL 18 oracle passes for the fixed CI seed budget.
* [ ] Generated expressions that mix untyped literals, numbers and text, in operators, comparisons, `IN` and set operations, give the same type, result or error as PostgreSQL 18. The first cases are examples E1 to E13 of [Ye and others, 2026](https://i.cs.hku.hk/~bruno/papers/toplas26.pdf), such as `'1.1' + 1`, which is an error, and `'1.1' + 1.1`, which is not. Set operations join in Milestone 5.2.
* [ ] Constant expressions that fail give the same error or result as PostgreSQL 18, also in a branch of `CASE` that is never taken ([ADR-0073](../decisions/0073-the-planner-causes-no-errors.md)).
* [ ] CI fails on a change that breaks one passing statement while fixing others, and on one that adds needless trips to FoundationDB. Both are shown once with a deliberately bad change.
* [ ] The scoreboard shows what to fix next, and the nightly rate on newly generated queries.

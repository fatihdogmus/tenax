# Other choices

What the owner chose about licences, versions, planning, applications and ways of working, and why. Decisions about design, architecture and verification are in
the [decision records](decisions/README.md) instead.

* The owner made these choices. **Ask before you change one.**
* An entry is short: what holds, why, and what was turned down. When a choice changes, edit its entry and keep the old choice in one sentence, so that nobody tries it again
  without knowing.
* "No reason given" means that the reason was not written down at the time.

Until 25 December 2026 these were decision records. The number in brackets is the old one. The full old texts are in Git: `git show 2c5c8e1:docs/decisions/`.

* [Licences and code from others](#licences-and-code-from-others)
* [Versions and platforms](#versions-and-platforms)
* [Planning](#planning)
* [Applications and benchmarks](#applications-and-benchmarks)
* [Ways of working](#ways-of-working)

## Licences and code from others

### Apache License 2.0

Tenax is released under the Apache License 2.0, because it has an explicit patent grant and is the licence that FoundationDB uses. Third-party material is listed in
`NOTICE`, also what comes from PostgreSQL, which stays under the PostgreSQL License.

*Before:* the MIT License, which has no explicit patent grant. (0006, 0007)

### No AGPL, GPL or source-available code

We copy nothing under these licences. No reason given.

* Reading such a project for ideas is allowed, for example `pgfdb` and `pgrust`. Running such a program as a separate program is allowed too, for example `sysbench`. Its code and
  scripts never go into the repository.
* Code ported from PostgreSQL is allowed. The file keeps PostgreSQL's copyright header, and `NOTICE` lists it.
* The cost: what such a project has solved must be written again, also a built-in version of an extension under such a licence. (0045)

### Code from CockroachDB

Only `v23.2.15` may be used (commit `3497fb02dce0beb6fc2bbf76c1ed7ad69cc31344`), because this version is open source now. This is a reading of the licence texts, not legal
advice.

| Version | State |
|---|---|
| `v23.2.15` | Apache License 2.0 since 2026-10-01 (`licenses/BSL.txt` in that version) |
| `v23.2.16` and later 23.2 releases | A newer, restrictive licence |
| `v24.1.0` | Business Source License until 2027-04-01 |
| `pkg/ccl` and other files under the CockroachDB Community License, in every version | Never become open source |

* No other version may be opened as a source, not even for a small fix. Never use files under the CockroachDB Community License.
* Some files come from others and may not be copied: `logic_test/with` from line 428 comes from a blog without a licence, and `pkg/workload/tpch` holds code from the TPC's
  generator.
* Keep the original header, mark the changes, and list the files in `NOTICE`. A ported file starts like this, above its original header:

```text
Ported to Blood from CockroachDB v23.2.15, <path>. Modified by the Tenax authors.
The Business Source License below changed to the Apache License 2.0 on 2026-10-01.
```

* If the original has no licence header, as the wire scripts, the second line says "The Business Source License of the original (see BSL.txt)" instead, and `BSL.txt` lies next
  to the files.

| What we take | Why | When |
|---|---|---|
| 39 of the 43 wire scripts in `pkg/sql/pgwire/testdata/pgtest`. The other four test only what CockroachDB or PostGIS has | They test the protocol message by message, as drivers use it. `psql` cannot | Milestone 1 |
| Eight files of `pkg/sql/logictest/testdata/logic_test`: `partial_index`, `upsert`, `lookup_join`, `select_index`, `union`, `order_by`, `check_constraints`, `decimal` | Odd values as index keys. CockroachDB also turns values into sorted bytes, so it breaks in the same places | Milestone 5 |

Running it is another matter than using its code: see [the databases to beat](#the-databases-to-beat).

*Before:* nothing at all from CockroachDB, because its licence was source-available. (0005, 0062)

### Borrowed tests

We take single test files from other open projects, only for cases that PostgreSQL's suite does not have, and record every answer from PostgreSQL 18. The owner approves each file. Their
own answers are never used, because they can differ from PostgreSQL's: one of CockroachDB's wire scripts expects an error text that PostgreSQL does not send. The rules are in
[testing.md](testing.md#borrowed-scenarios).

*Turned down:* all of CockroachDB's SQL tests, 31,420 more statements. A sample suggests that only about half would agree with PostgreSQL after a conversion, and most of those
repeat PostgreSQL's own suite. Most of YugabyteDB's tests are edited copies of PostgreSQL's, so only a few are worth taking. (0080, 0081)

### Nothing from Citus or SQLsmith

*Turned down:* tests from Citus (AGPL) and code from SQLsmith (GPL). CockroachDB's own query generator is out too, because a comment in it says that it is based on SQLsmith.
Tenax writes its own generator, and its own version of the ideas TLP and NoREC. (0082)

### Recordings count as code

A recording of an application's SQL contains the application's queries, so it is treated like its code. This is the careful reading, not legal advice.

* **May be in the repository,** with an entry in `NOTICE`: applications under the MIT, BSD or Apache licence, such as Gitea, Keycloak, Temporal, Fineract, Healthchecks and
  Umami.
* **Never in the repository, nor as a CI artifact:** all others, such as Redmine (GPL), Nextcloud and Synapse (AGPL). We commit only our own configuration, the exact version of
  the image and the expected number of statements. Whoever needs the recording makes it again.
* Files under the MPL stay out as well, until there is a reason to look at it again. (0116)

## Versions and platforms

[VERSIONS.md](VERSIONS.md) has every pin.

### Any PostgreSQL 18

*Before:* Tenax followed PostgreSQL 18 without a minor version. Now it [follows 18.6](decisions/0075-postgresql-18-6.md), the version of its parser. (0017)

### Exact pins

Every dependency, image and CI action is pinned to an exact version, mostly with a checksum or a commit. No reason given. Check that a version exists before pinning it, and change
all places of a pin together. A change needs the owner, except for Blood. Not pinned are tools of the machine, such as the C compiler and Docker, and the content of the CI
runner. (0019)

### Weekly Blood upgrade

Blood is pinned and upgraded every week, in a change of its own that runs every check. If something fails and cannot be adapted, the old pin stays and the problem is
[written down](blood-problems.md). This is the one dependency that does not need the owner each time. No reason given.

*Turned down:* upgrading between milestones, and always using the latest version. (0010)

### Blood's gaps

When Blood blocks us, we work around it, write it down with the smallest program that shows it, and report it once the owner agrees. A workaround may be a small piece of C in a package that may
already call C. Problems, workarounds and reports are listed in [blood-problems.md](blood-problems.md). Without a workaround, work stops and the owner decides. No reason given.

*Turned down:* an own fork of Blood, and switching to Rust. Blood takes no outside pull requests. (0011)

### Linux only

Tenax supports Linux on x86-64 and arm64. No reason given. macOS may work for development. arm64 is tested before each milestone gate and not on every push, so a fault that shows only there can stay
unnoticed until then. (0044)

### A chiselled image

The image of Tenax has no shell and no package manager that an attacker could use. It holds Tenax, FoundationDB's client library, and the few files of Ubuntu 26.04 that both need: the C library,
zlib and the time zones. Canonical's tool `chisel` picks these files while the image is built. The tool is under the AGPL and is only run, never copied from, and it is not in the image. Tests use the same image that we publish.

* **Fixes come from building again,** which takes the newest version of each file from Ubuntu. So two builds from the same commit can differ.
* **Tenax ships no time zone table of its own,** neither in the program nor in the repository. When a country changes its rules, we publish the image again. Whoever runs Tenax without the image updates the package
  `tzdata`.
* There is no shell for `docker exec`.

*Turned down:* Google's distroless image (`base-debian13`). It is larger, and its C library is older than that of the development machine, so a program that is built there does not start. All of Ubuntu,
which is about four times as large and has a shell.

### C code in two packages

*Before:* only the parser and the FoundationDB client could call C. The prototype showed that the bridge into FoundationDB's simulator needs a package of its own, so
[three may now](decisions/0042-three-ffi-packages.md). (0012)

## Planning

The [plan](plan/README.md) has the milestones.

### Correct first, fast later

Make it work, make it right, make it fast, in that order. Speed is measured from Phase 1 on, but the owner sets targets in numbers only after Milestone 7, because at the start they would be guesses. Until then the direction is to beat [CockroachDB and YugabyteDB](#the-databases-to-beat).
Work stops for the owner's approval only at the [gates of the plan](plan/README.md#when-the-owner-approves), and no document gives time estimates. The cost: TLS, permissions and backups come late.

**One round of speed comes early,** as soon as one table can be created, written and read through SQL, and before `UPDATE` and later features. The first [benchmarks](benchmarks/README.md) showed that
every statement costs too much, and what each statement costs is cheaper to repair while the engine is small. Each step begins with a measurement and ends with a recorded run. The cost: features wait.

*Turned down:* hard speed targets from the start. (0013)

*Before:* work stopped after every milestone. Now that several parts are built at the same time, that would leave them waiting.

### A throwaway prototype

Milestone P was built first and then deleted, to find blockers in Blood before anything was built on them. It answered its four questions
([ADR-0001](decisions/0001-fdb-callbacks.md) to [ADR-0004](decisions/0004-fdbserver-simulator-bridge.md)). It was built in commit `2c4d284` and deleted in `1e327f6`. Two source files of its
parser package live on in `parser-ffi/`. (0014)

### Whole files were not enough

*Before:* Phase 1 was compatible enough when every Tier A file passed. The audit of the tests showed that every file about joins, constraints or sequences also needs a later feature,
so whole files say little. [Single statements](decisions/0043-core-statements.md) are now a second gate. (0051)

### B-tree indexes first

B-tree indexes come in Phase 1, because they map directly onto FoundationDB's sorted keys. GIN indexes come in Phase 3, with `jsonb`, arrays and full-text search, which they are for. GiST, SP-GiST and
BRIN come after v1.0, with no reason given. (0024)

### `btree_gin` before the other extensions

The built-in extensions come after v1.0 ([ADR-0041](decisions/0041-built-in-extensions.md)). `btree_gin` is the one exception, and comes with the GIN indexes in
[11.3](plan/milestone-11.3.md): the indexes of Temporal's search database begin with a plain column, which needs it, and [12.4](plan/milestone-12.4.md) ends with that database working. It should be
small once GIN indexes exist.

*Turned down:* leaving Temporal's search database on PostgreSQL until after v1.0.

### Real clusters early

Network splits, killed processes and moving data are tested on a real cluster in Milestone 4, before joins and indexes, so that the behaviour under failures is right while the engine is still small. The
cost: this first proof cannot cover later features, and long runs are started by hand. (0055)

### RocksDB for fault tests and benchmarks

From Milestone 4 on, they run on FoundationDB's RocksDB engine (`ssd-rocksdb-v1`), because FoundationDB's developers run it in production and support it. The cluster of `compose.yaml` uses it too, so that we develop on the engine that we test and measure.

* The benchmarks of clusters also run on Redwood (`ssd-redwood-1`) and publish both. It is the successor of SQLite (`ssd`), which they no longer measure. Every published result names the engine.
* RocksDB tidies up its files in the background, so runs must be long enough to include that. How it copes with the small memory limits of our containers is not known. Tried so far: it starts with the pinned image and
  stores a key.
* *Turned down:* SQLite, which FoundationDB mentions only as the slower engine, and Redwood as the main engine, because it is in production but has no maintainer
  ([feature status at 8.0.1](https://github.com/apple/foundationdb/blob/8.0.1/design/feature-status.md)).
* Look again after the [full comparison](plan/milestone-5.7.md#after-this-part). (0109)

## Applications and benchmarks

### Gitea and Keycloak

Phase 1 is proven with both, unmodified: one in Go and one in Java, so two drivers and two styles of SQL ([audit](audit/application-sql.md)). Both must pass
their own integration and end-to-end tests, like the applications below, because an application that starts does not yet work.

*Turned down:* dropping Keycloak because it needs arrays. That would not have helped: the JDBC driver and `\d` in `psql` need them too. (0057, 0072)

### The first start of Keycloak

Keycloak creates its tables in its normal first start, unmodified. That keeps one transaction open for much longer than five seconds, which works since
[ADR-0061](decisions/0061-renew-the-snapshot.md), because nobody changes what it has read.

*Turned down:* its own SQL export (`migration-strategy=manual`). In version 26.8.2 it creates four indexes a second time, so it fails on PostgreSQL too, and every user would have to
repair it by hand. (0071)

### Seven more applications

About 50 open source applications were read, and twelve recorded ([results](audit/applications.md)). Seven must run on Tenax, each in the first milestone that has what it needs, because
two applications show little of what programs really send.

| Milestone | Application | What it adds |
|---|---|---|
| 7 | Temporal, its core database (Go) | Many transactions at once. It expects row locks that wait, so it may be slow. Its search database stays on PostgreSQL until Milestone 12 |
| 7 | Redmine (Ruby on Rails) | The widest range of queries, 5,871 tests |
| 7 | Nextcloud (PHP) | 6,388 database tests. Needs `tenax.skip_locked`, and a database user that may not create roles |
| 11 | Healthchecks (Python with Django) | 1,796 tests in two minutes. Needs the type `inet` |
| 11 | Fineract (Java) | A bank: `numeric`, many schema changes. Its installation needs JSON functions and `uuid-ossp` |
| 12 | Umami (TypeScript with Prisma) | Statistics queries, tests over HTTP. It creates `pgcrypto`, but does not use it |
| 12 | Synapse (Python) | The largest load, and it repeats after `40001` |

*Turned down:* the other five. Vikunja uses the same database library as Gitea. River and Lemmy need features planned for after v1.0. Unleash and Miniflux are good substitutes. (0112)

### A small part of arrays

Keycloak, Gitea, the JDBC driver and `\d` need some of arrays, and `row_number()`. So Milestone 5 builds [that part](audit/application-sql.md#1-a-small-part-of-arrays), and Redmine needs arrays compared and sorted, which [Milestone 5.6](plan/milestone-5.6.md) adds; the rest stays in Phase 3.
Redmine and Nextcloud added `array_agg`, `array_position`, `generate_subscripts`, `COMMENT` and `DISCARD ALL`. The tiers still count all of this as Tier B.

*Turned down:* all of arrays in Phase 1. It would have made only four more test files Tier A: `text`, `regex`, `prepare` and `sanity_check`. (0069, 0070, 0112)

### Deferrable foreign keys in Phase 1

Foreign keys that are checked at `COMMIT` are in Milestone 5, because Django makes every foreign key this way, and Milestone 7 runs Django's tests. It fits the design: writes wait in memory until
`COMMIT` anyway. Deferrable `UNIQUE`, `PRIMARY KEY` and `EXCLUDE` constraints stay in Phase 3. How it works is in [transactions.md](transactions.md#foreign-keys).

*Turned down:* accepting the words and checking at once, because a correct program would then get an error for inserting a child first. (0113)

### Stored JSON in Phase 1

`json` and `jsonb` columns can be stored and read back from Milestone 5 on, because 10 of 13 recorded databases create one at their first start, and 1,314 of the 1,485 queries that need JSON do
nothing else with it.

* `json` keeps the text as it was written. `jsonb` gives PostgreSQL's form: keys sorted, duplicates removed, numbers as `numeric`.
* Operators, functions, comparison and indexes stay in Milestone 11. Until then they are errors (`0A000`), never wrong answers. So `SELECT DISTINCT` on a `jsonb` column fails.
* The stored form of `jsonb` is chosen before its operators exist. If the choice is bad, it can change, because [stored formats have versions](decisions/0048-stored-format-versions.md).

*Turned down:* all of JSON in Phase 1, which is large, and only 171 of 15,982 recorded queries need it. (0114)

### The databases to beat

**CockroachDB and YugabyteDB are the target.** They solve the same problem as Tenax: PostgreSQL's protocol on data that is spread over several machines. The goal is to be faster than both, on the same machine, with the same statements and the same number of copies.

PostgreSQL stays in every comparison, as the mark of how fast a statement can be when all data is in the memory of one server. It is not the target, because it does not pay for spreading the data.

* **We run both ourselves and publish the results,** with the exact commands, so that anybody can repeat them. The page is [others](benchmarks/others/README.md).
* **CockroachDB's licence** allows one node for tests without a key. Whoever runs a benchmark must publish everything that is needed to repeat it, must give it to Cockroach Labs too, and must let them benchmark Tenax. Tenax is open source, so we lose nothing by that. This is a reading of the licence, not legal advice. More than one node needs a key after seven days.
* **`pgbench` measures the time** for all databases, also for large queries. `testkit` checks the answers. Times from two tools cannot be compared.
* Being correct still comes first: no isolation level, check or wait for the disk is given up to win.

*Before:* PostgreSQL was the only reference, and CockroachDB was compared only with the numbers it publishes.

### Published benchmarks

We run the same kinds of benchmarks that CockroachDB and YugabyteDB publish, so that results can be read next to theirs, and one of our own for speed while things break
([benchmarks](benchmarks/README.md)). The numbers that others publish are a reference and not a target, because they come from other machines. A run counts only if its data is consistent afterwards.

*Turned down:* TPC-E, TPC-DS and vector benchmarks, because they test things that v1.0 does not aim at. (0060)

### One development machine

Everything that v1.0 needs runs on the development machine, because this is one person's project without a budget for hardware. PostgreSQL 18, CockroachDB and YugabyteDB run there too, one at a time, with the same
limits. The cost: all nodes share one machine and disk, so such runs show no real network cost, no large scale and no hardware failure, and every report says so.

**One exception:** the first full comparison of clusters runs on real machines, [after Milestone 5.7](plan/milestone-5.7.md#after-this-part). It keeps the development machine busy for hours, and nothing else can run meanwhile. If the
machines are rented, the owner approves the cost first.

*Before:* comparisons on rented machines. All others stay optional, and the owner approves the cost first. (0061, 0063)

## Ways of working

### Test first

The failing test comes before the code, and must be seen to fail for the right reason. A test that nobody saw fail proves nothing. The steps are in the `tdd` skill, and the rule is in
[testing.md](testing.md#the-default-method). Pure refactors, renames, documents and configuration are exempt. (0066)

### No comments in code

The owner's reason: comments always end up lying. The code changes and they stay behind, with old facts and old decisions, and they clutter the code. The code itself is the truth. A reason that code cannot show goes
into the documents. The rule and its two exceptions are in `AGENTS.md`. The cost: the reason is not next to the line it explains. (0067)

### No special cases for tests

Engine code never recognises a test or a benchmark, by its file name, query text, table names or expected values. A failing test is fixed by fixing the general behaviour. No reason given at the time. No check finds such code directly,
so reviewers look for it, and from Milestone 3 on the rate on newly generated queries shows it. (0048)

### Planted bugs

Whoever reviews a change of behaviour builds one likely mistake into it by hand, and a test must notice. A test that failed once may still miss the next likely mistake. From Milestone 6 on, a tool does this on a larger
scale. In one team's report from 2026, a suite written by agents left a third of the planted mistakes unnoticed. See also [SpecBench](https://arxiv.org/pdf/2605.21384), section 3.6.

*Turned down:* building the tool now, or waiting for Milestone 6. (0106)

### No skipped tests

CI fails if a test is left out with `@skip` or `@target`, because `blood test` succeeds even if every test is skipped, and switching off a failing test is the easiest way to a green run. Switching one off needs the
owner. arm64 may need a test for one platform later. (0087)

### PostgreSQL's bugs

If PostgreSQL itself is wrong, the difference goes into the ledger as `postgres-bug`, so that nobody has to copy the bug. An entry needs proof: PostgreSQL's own bug report or fix, or the sentence of the
manual or the standard that it breaks. "We think ours is better" is not a reason. Look again if there are more than a handful of entries. (0107)

### Public repository, hosted CI

The repository is public from the start, and CI runs only on GitHub's machines. That is free, and a machine of our own would let pull requests from strangers run code on it. **Never register a self-hosted runner.** Suites
that are too heavy run by hand before each milestone gate ([workflow.md](workflow.md#ci)). The cost: unfinished work can be seen by everyone.

*Turned down:* publishing at v1.0 with CI on a machine of our own. (0056)

### Decision records

Major decisions about design, architecture and verification are written down as records, and rejected and replaced ones stay, so that nobody repeats what was tried. What deserves one is in
[decisions/README.md](decisions/README.md#when-to-write-one).

*Before:* a record for every major choice. That gave 116 records, many of them about licences, planning and ways of working, which are now on this page. (0085)

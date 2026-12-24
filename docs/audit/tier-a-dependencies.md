# What the Tier A tests depend on

Status: **approved by the owner.** The split is in `testkit/tiers.toml`, and the counts for every test are in
[regression-features.md](regression-features.md).

## Result

PostgreSQL 18.6 has 233 regression tests: 26 in Tier A, 163 in Tier B and 44 in Tier C.

The 26 tests of Tier A, with 2350 statements:

- **Setup:** `test_setup`
- **Types:** `boolean`, `char`, `varchar`, `int2`, `int4`, `int8`, `oid`, `date`, `time`, `timestamp`, `timestamptz`, `numeric_big`
- **Text:** `md5`, `unicode`, `euc_kr`, `comments`
- **Queries:** `select_distinct_on`, `select_implicit`, `select_having`, `delete`, `functional_deps`
- **`COPY`:** `copyselect`, `copyencoding`
- **Other:** `dbsize`, `misc_sanity`

**This list is much shorter than the plan expects.** The plan puts joins, aggregates, subqueries, constraints, sequences,
transactions and `INSERT` in Tier A. No file about any of these can be: each mixes in statements that need
arrays, functions, partitions or triggers, which the plan has in Phase 3.

## Decisions of the owner

- **A second gate for Phase 1** counts single statements in the [37 core files](#the-core-files) below. The rules are in
  [testing.md](../testing.md#the-core-statements), and Milestones 3 and 5 use the same count.
- **A small part of arrays, and `row_number()`,** move into Milestone 5 ([application-sql.md](application-sql.md)). Moving all of arrays
  would have made 4 more files Tier A: `text`, `regex`, `prepare` and `sanity_check`.
- **The tier of every test** is as listed in `testkit/tiers.toml`. `bitmapops` moved from Tier A to Tier C, because it
  [writes too much in one transaction](#tests-too-large-for-one-transaction).
- **Features the plan does not mention are Tier B**, because no milestone of Phase 1 builds them: table inheritance,
  cursors, rules, `COMMENT`, deferrable constraints, own aggregates, operators and base types, the types `timetz`, `bit`, `money`,
  `xml`, `xid` and `pg_lsn`, network and geometric types, `TABLESAMPLE`, `SEARCH` and `CYCLE`, large objects, event triggers, extended
  statistics, and server and database settings. Since then, `COMMENT`, deferrable foreign keys, stored JSON and `DISCARD ALL` have
  [moved into Milestone 5](../decisions/0112-more-applications.md) for real applications. The tiers did not change.
- **The tests placed by hand** stay where [the table below](#placed-by-hand) puts them.

## How the split was made

`testkit audit` parses every statement of every test with PostgreSQL's own parser. `testkit/features.toml` says which parts of the
parse tree, types, functions and commands belong to which feature, and gives each feature the tier the plan gives it. A
statement needs the highest tier among its features. If a table was made with a Tier B feature, later statements that use the table
need that feature too. Anything the rules do not know counts as Tier B, so nothing unknown gets into Tier A.

A test is then:

- **A** if no statement needs Tier B and at most a tenth need Tier C;
- **C** if more statements need Tier C than Tier B, and more than a tenth of all do;
- **B** otherwise.

`EXPLAIN` does not count here, because it is spread over tests of everything.

### Placed by hand

| Tests | By count | Placed in | Why |
|---|---|---|---|
| `test_setup` | B | A | All other tests need its tables, and Milestone 3 must run it |
| `encoding`, `misc_functions`, `sysviews` | C | B | They test ordinary functions and views; the count is high because of helper functions in C |
| `gist`, `spgist`, `index_including_gist`, `create_index_spgist` | B | C | The plan excludes these index types |
| `vacuum`, `cluster`, `indirect_toast`, `reloptions` | B | C | They test physical storage |
| `explain`, `select_parallel`, `incremental_sort`, `memoize`, `equivclass`, `predicate`, `stats_ext` | B | C | They test the shape of plans and the planner's estimates |
| `collate.windows.win1252` | B | C | It runs only on Windows |
| `bitmapops` | A | C | One `INSERT` is [too large for a transaction](#tests-too-large-for-one-transaction). It tests lossy bitmaps, a detail of how PostgreSQL uses memory. Testing layers 4 and 6 cover its plain `AND` and `OR` queries |

`numeric_big` and `reindex_catalog` are in no schedule of PostgreSQL. The runner runs them last.

## What test_setup needs

It must run without an error before anything else can pass. Outside Tier A it contains:

| Needs | Lines | The least that is enough |
|---|---|---|
| Types `point` and `path` | 87, 89, 170, 205 and their data | Read, store and print values. No functions or operators |
| Table inheritance, also from two parents | 180, 189, 197, 214, 222 | Copy the columns and note the parents. Until Phase 3, reading a parent without `ONLY` must be an error, because the children's rows would silently be missing |
| An enum type and two range types | 232, 238, 244 | Catalog entries |
| SQL functions, in both ways to write them | 255, 269, 278, 288 | Store them. Calling one is an error until Phase 3 |
| Hash operator classes | 265, 274 | Catalog entries |
| A function in C, `binary_coercible` | 246 | Written in Blood, as Milestone 3 plans |
| `GRANT` on a schema | 20 | Accept it |
| `CREATE TABLESPACE` with an empty location | 28 | Accept it and do nothing |

It also needs `VACUUM` and `VACUUM ANALYZE` that do nothing, `CREATE TABLE AS`, `COPY` from a file on the server (the server must see
the suite's `data/` directory), a table without columns of its own, regular expressions, and the settings
`synchronous_commit` and `allow_in_place_tablespaces`.

Of its tables, the other Tier A tests use only `int2_tbl`, `int4_tbl`, `int8_tbl`, `onek` and `tenk1`.

## Hidden needs in the other Tier A tests

Not in the plan, or easy to miss:

| Needs | Where |
|---|---|
| Time zone data: all names, abbreviations and past rules | `timestamptz`, `timestamp`, `time`, `date` |
| Conversion from `LATIN1`, `EUC_JP` and `EUC_KR`, also as `client_encoding` | `copyencoding`, `euc_kr` |
| Unicode tables: normalization and assigned characters | `unicode` |
| Turning a stored view back into SQL (`pg_get_viewdef`) | `timestamptz` |
| Error text as a value: `pg_input_is_valid` and `pg_input_error_info` | all the type tests |
| `int2vector` and `oidvector`, which the system catalogs use | `int2`, `oid` |
| Temporary tables and views | `char`, `varchar`, `timestamptz`, `functional_deps` |
| `VACUUM ANALYZE` and `ANALYZE` that do nothing | `select_distinct_on`, `numeric_big` |
| A planner setting, `enable_hashagg`, accepted and ignored | `select_distinct_on` |
| `ORDER BY ... USING` an operator | `select_distinct_on` |
| A primary key that a view depends on, and a prepared statement that fails once the key is gone | `functional_deps` |
| Several statements in one message, some of them `COPY` | `copyselect` |
| Catalog details without a meaning in Tenax, such as `reltoastrelid` and `attstorage` | `misc_sanity` |

[regression-features.md](regression-features.md#what-the-tier-a-tests-contain) lists every statement type, type, function, operator and
setting in these tests.

Eight statements in Tier A print an `EXPLAIN` plan, which Tenax will never match: `timestamptz` line 680 and `select_distinct_on` lines
21, 35, 40, 59, 65, 71 and 77. They will need entries in the ledger, in the category `plan-output`.

## Tests too large for one transaction

FoundationDB allows 10 MB per transaction, counting keys and conflict ranges too, and Tenax never splits a statement
([ADR-0025](../decisions/0025-one-foundationdb-transaction.md)). So some tests cannot pass before [long transactions](../future/long-transactions.md) exist, whatever else works.

| Test | Lines | What it writes at once | Size | Consequence |
|---|---|---|---|---|
| `bitmapops` | 17-19 | 70,000 rows of over 100 characters | 13 to 15 MB, estimated | Tier C |
| `btree_index` (Tier B, a [core file](#the-core-files)) | 400-405 | 80,000 rows of four `bigint` columns, then a primary key over all four, then a `DELETE` of nearly all | Not known | Measure it in Milestone 2 with the real codecs |

These two were found by reading. The other tests have not been checked for this.

## Close to Tier A

These need only a few statements of Tier B:

| Test | Statements | What is missing |
|---|---|---|
| `numerology` | 1 of 89 | One `DO` block |
| `oidjoins` | 1 of 1 | One `DO` block |
| `sanity_check` | 1 of 3 | Arrays |
| `uuid` | 2 of 68 | One window function, one array, and a hash index (Tier C) |
| `select_distinct` | 2 of 101 | One helper function in PL/pgSQL |
| `psql_crosstab` | 3 of 32 | Window functions |
| `regproc` | 4 of 107 | Full-text search types and roles, only as names |
| `numeric` | 6 of 1058 | The type `pg_lsn` |
| `prepare` | 7 of 33 | Arrays |
| `psql_pipeline` | 12 of 363 | A deferrable primary key |
| `text` | 14 of 73 | Arrays |

## The core files

What the plan calls Tier A is mostly in these files. "Only A" counts the statements that need nothing else.

| Test | Only A | All | | Test | Only A | All | | Test | Only A | All |
|---|---|---|---|---|---|---|---|---|---|---|
| `numeric` | 1050 | 1058 | | `with` | 174 | 307 | | `btree_index` | 94 | 135 |
| `float8` | 172 | 184 | | `limit` | 42 | 86 | | `index_including` | 46 | 137 |
| `text` | 59 | 73 | | `insert` | 56 | 400 | | `create_view` | 288 | 343 |
| `strings` | 463 | 507 | | `insert_conflict` | 157 | 261 | | `identity` | 189 | 288 |
| `interval` | 434 | 446 | | `update` | 67 | 289 | | `sequence` | 223 | 265 |
| `uuid` | 62 | 68 | | `returning` | 69 | 145 | | `temp` | 156 | 211 |
| `select` | 70 | 87 | | `truncate` | 124 | 193 | | `namespace` | 36 | 42 |
| `select_distinct` | 84 | 101 | | `create_table` | 94 | 350 | | `transactions` | 392 | 434 |
| `case` | 46 | 64 | | `alter_table` | 1013 | 1749 | | `prepare` | 26 | 33 |
| `join` | 599 | 925 | | `constraints` | 388 | 607 | | `copy` | 72 | 118 |
| `aggregates` | 305 | 556 | | `foreign_key` | 671 | 1267 | | `copy2` | 167 | 290 |
| `subselect` | 199 | 356 | | `create_index` | 398 | 708 | | `psql_pipeline` | 347 | 363 |
| `union` | 133 | 198 | | | | | | **All 37** | **8965** | **13644** |

## Limits of this audit

- The parser shows syntax and names, not types. A function that has versions for Tier A types and others counts as Tier A, even if a
  statement uses one of the others.
- SQL inside the text of a function is not read. Such functions are in Tier B anyway.
- A statement that only uses rows which a Tier B statement wrote counts as Tier A.
- 79 statements outside Tier A could not be sorted and count as "unclassified". `testkit/out/testkit audit --unknown` lists them. Most are made to fail, or
  hold psql variables that the audit cannot fill in.

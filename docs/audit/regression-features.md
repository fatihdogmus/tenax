# Features used by PostgreSQL's regression tests

Written by `testkit audit`. Do not edit it by hand. `testkit/features.toml` holds the rules, and
[tier-a-dependencies.md](tier-a-dependencies.md) explains the result.

## Tests

"Tier" is what `testkit/tiers.toml` says, and "by count" what the rule in
[tier-a-dependencies.md](tier-a-dependencies.md) gives. A, B and C count statements by the highest
tier they need, with those that are in C only because of EXPLAIN in brackets. The last column lists
the tests whose tables, types or functions a test uses, except `test_setup`.

| Test | Tier | By count | Statements | A | B | C | Features outside Tier A (statements) | Needs |
|---|---|---|---|---|---|---|---|---|
| test_setup | A | B | 79 | 44 | 33 | 2 | geometric types (23), table inheritance (15), SQL functions (5), ranges (2), user-defined aggregates and operators (2), enums (1), roles and privileges (1), tablespaces (1), C functions (1) |  |
| boolean | A | A | 99 | 99 | 0 | 0 |  |  |
| char | A | A | 32 | 32 | 0 | 0 |  |  |
| name | B | B | 40 | 22 | 18 | 0 | arrays (17), PL/pgSQL (1) |  |
| varchar | A | A | 22 | 22 | 0 | 0 |  |  |
| text | B | B | 73 | 59 | 14 | 0 | arrays (14) |  |
| int2 | A | A | 76 | 76 | 0 | 0 |  |  |
| int4 | A | A | 94 | 94 | 0 | 0 |  |  |
| int8 | A | A | 174 | 174 | 0 | 0 |  |  |
| oid | A | A | 37 | 37 | 0 | 0 |  |  |
| float4 | B | B | 100 | 89 | 9 | 2 | user-defined aggregates and operators (11), user-defined base types, casts and conversions (11), SQL functions (2), bit string types (2), C functions (2), composite types (1) |  |
| float8 | B | B | 184 | 172 | 10 | 2 | user-defined aggregates and operators (12), user-defined base types, casts and conversions (12), SQL functions (2), bit string types (2), C functions (2), composite types (1) |  |
| bit | B | B | 133 | 6 | 127 | 0 | bit string types (127) |  |
| numeric | B | B | 1058 | 1050 | 6 | 2 | transaction ID and WAL position types (6), physical storage and maintenance (2) |  |
| txid | B | B | 47 | 22 | 25 | 0 | transaction ID and WAL position types (23), PL/pgSQL (2), SQL functions (2) |  |
| uuid | B | B | 68 | 62 | 2 | 4 (3) | EXPLAIN output (3), window functions (1), arrays (1), GiST, SP-GiST, BRIN and hash indexes (1) |  |
| enum | B | B | 172 | 34 | 137 | 1 | enums (134), arrays (15), SQL functions (7), composite types (6), PL/pgSQL (5), domains (5), unclassified (2), GiST, SP-GiST, BRIN and hash indexes (1) |  |
| money | B | B | 113 | 0 | 113 | 0 | money type (113) |  |
| rangetypes | B | B | 419 | 90 | 306 | 23 (16) | ranges (311), functions only for types outside Tier A (95), SQL functions (31), arrays (24), EXPLAIN output (16), composite types (10), domains (8), roles and privileges (8), GiST, SP-GiST, BRIN and hash indexes (7), JSON and JSONB (1) |  |
| pg_lsn | B | B | 31 | 1 | 29 | 1 (1) | transaction ID and WAL position types (30), EXPLAIN output (1) |  |
| regproc | B | B | 107 | 103 | 4 | 0 | full-text search (2), roles and privileges (2) |  |
| strings | B | B | 507 | 463 | 30 | 14 (9) | arrays (28), EXPLAIN output (9), physical storage and maintenance (5), unclassified (2) |  |
| md5 | A | A | 14 | 14 | 0 | 0 |  |  |
| numerology | B | B | 89 | 88 | 1 | 0 | PL/pgSQL (1) |  |
| point | B | B | 43 | 18 | 24 | 1 | geometric types (22), functions only for types outside Tier A (12), arrays (2), GiST, SP-GiST, BRIN and hash indexes (1) |  |
| lseg | B | B | 16 | 0 | 16 | 0 | geometric types (16) |  |
| line | B | B | 35 | 0 | 35 | 0 | geometric types (35) |  |
| box | B | B | 101 | 14 | 71 | 16 (14) | geometric types (87), functions only for types outside Tier A (29), EXPLAIN output (14), window functions (8), GiST, SP-GiST, BRIN and hash indexes (2) |  |
| path | B | B | 23 | 0 | 23 | 0 | geometric types (23) |  |
| polygon | B | B | 62 | 11 | 37 | 14 (13) | geometric types (51), functions only for types outside Tier A (14), EXPLAIN output (13), window functions (4), GiST, SP-GiST, BRIN and hash indexes (1) |  |
| circle | B | B | 22 | 1 | 21 | 0 | geometric types (21), functions only for types outside Tier A (1) |  |
| date | A | A | 271 | 271 | 0 | 0 |  |  |
| time | A | A | 44 | 44 | 0 | 0 |  |  |
| timetz | B | B | 57 | 4 | 53 | 0 | time with time zone type (53) |  |
| timestamp | A | A | 177 | 177 | 0 | 0 |  |  |
| timestamptz | A | A | 406 | 405 | 0 | 1 (1) | EXPLAIN output (1) |  |
| interval | B | B | 446 | 434 | 11 | 1 (1) | time with time zone type (6), PL/pgSQL (5), SQL functions (5), EXPLAIN output (1) |  |
| inet | B | B | 116 | 10 | 98 | 8 (6) | network address types (106), EXPLAIN output (6), functions only for types outside Tier A (3), GiST, SP-GiST, BRIN and hash indexes (2) |  |
| macaddr | B | B | 35 | 1 | 33 | 1 | network address types (34), GiST, SP-GiST, BRIN and hash indexes (1) |  |
| macaddr8 | B | B | 71 | 1 | 69 | 1 | network address types (70), GiST, SP-GiST, BRIN and hash indexes (1) |  |
| multirangetypes | B | B | 619 | 84 | 533 | 2 | ranges (505), functions only for types outside Tier A (213), SQL functions (39), arrays (25), composite types (18), roles and privileges (16), domains (7), PL/pgSQL (2), GiST, SP-GiST, BRIN and hash indexes (2), JSON and JSONB (1), unclassified (1) | rangetypes |
| geometry | B | B | 162 | 3 | 155 | 4 (2) | geometric types (155), functions only for types outside Tier A (40), arrays (14), EXPLAIN output (2), GiST, SP-GiST, BRIN and hash indexes (2) | box, circle, line, lseg, path, polygon |
| horology | B | B | 399 | 358 | 37 | 4 (4) | time with time zone type (37), EXPLAIN output (4) | date, interval, time, timestamp, timestamptz, timetz |
| tstypes | B | B | 238 | 2 | 236 | 0 | full-text search (236), arrays (18), functions only for types outside Tier A (11) |  |
| regex | B | B | 105 | 55 | 41 | 9 (9) | arrays (50), EXPLAIN output (9) |  |
| type_sanity | B | B | 66 | 53 | 10 | 3 | arrays (10), SQL functions (2), C functions (2), PL/pgSQL (1), JSON and JSONB (1), ranges (1), full-text search (1), roles and privileges (1), time with time zone type (1), bit string types (1), money type (1), network address types (1), geometric types (1), transaction ID and WAL position types (1), row versions (ctid, xmin and the like) (1) |  |
| opr_sanity | B | B | 133 | 74 | 56 | 3 | arrays (53), table inheritance (4), functions only for types outside Tier A (4), row versions (ctid, xmin and the like) (3) |  |
| misc_sanity | A | A | 5 | 5 | 0 | 0 |  |  |
| comments | A | A | 7 | 7 | 0 | 0 |  |  |
| expressions | B | B | 81 | 29 | 45 | 7 (4) | user-defined aggregates and operators (28), user-defined base types, casts and conversions (26), SQL functions (24), PL/pgSQL (21), EXPLAIN output (4), C functions (3), time with time zone type (2), geometric types (1) |  |
| unicode | A | A | 32 | 32 | 0 | 0 |  |  |
| xid | B | B | 84 | 11 | 72 | 1 | transaction ID and WAL position types (73), PL/pgSQL (2), SQL functions (2), GiST, SP-GiST, BRIN and hash indexes (1) |  |
| mvcc | C | C | 11 | 8 | 1 | 2 | physical storage and maintenance (2), PL/pgSQL (1) |  |
| database | B | B | 16 | 5 | 11 | 0 | roles and privileges (7), server and database settings (4), arrays (1) |  |
| stats_import | B | B | 150 | 79 | 67 | 4 | arrays (56), planner statistics (36), ranges (10), JSON and JSONB (9), composite types (9), partitioning (4), lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (4), table inheritance (1) |  |
| encoding | B | C | 81 | 48 | 10 | 23 | SQL functions (32), C functions (23), PL/pgSQL (2), arrays (2), JSON and JSONB (1) |  |
| euc_kr | A | A | 5 | 5 | 0 | 0 |  |  |
| copy | B | B | 118 | 72 | 42 | 4 | partitioning (25), triggers (10), geometric types (6), materialized views (5), table inheritance (5), extensions and foreign data wrappers (4), SQL functions (3), PL/pgSQL (2) |  |
| copyselect | A | A | 37 | 37 | 0 | 0 |  |  |
| copydml | B | B | 62 | 16 | 46 | 0 | rules (44), triggers (6), SQL functions (2), PL/pgSQL (1) |  |
| copyencoding | A | A | 22 | 22 | 0 | 0 |  |  |
| insert | B | B | 400 | 56 | 342 | 2 | partitioning (256), table inheritance (138), arrays (63), composite types (47), domains (41), roles and privileges (20), triggers (16), rules (8), SQL functions (7), PL/pgSQL (4), physical storage and maintenance (2) |  |
| insert_conflict | B | B | 261 | 157 | 80 | 24 (22) | partitioning (55), table inheritance (27), EXPLAIN output (22), geometric types (7), triggers (5), updatable views (5), SQL functions (2), PL/pgSQL (1), row versions (ctid, xmin and the like) (1), GiST, SP-GiST, BRIN and hash indexes (1) |  |
| create_function_c | C | C | 10 | 6 | 0 | 4 | C functions (4), SQL functions (3) |  |
| create_misc | B | B | 88 | 17 | 71 | 0 | table inheritance (71), geometric types (22) |  |
| create_operator | B | B | 90 | 31 | 59 | 0 | user-defined aggregates and operators (29), roles and privileges (20), SQL functions (7), enums (7), composite types (6), COMMENT (3), PL/pgSQL (1) |  |
| create_procedure | B | B | 115 | 15 | 100 | 0 | PL/pgSQL (58), SQL functions (36), roles and privileges (9), arrays (3), other psql listings (2), composite types (1) |  |
| create_table | B | B | 350 | 94 | 249 | 7 (2) | partitioning (227), table inheritance (139), SQL functions (20), domains (12), arrays (6), composite types (5), physical storage and maintenance (5), money type (4), geometric types (4), unclassified (4), triggers (3), transaction ID and WAL position types (3), user-defined aggregates and operators (2), COMMENT (2), EXPLAIN output (2), PL/pgSQL (1), window functions (1) |  |
| create_type | B | B | 88 | 12 | 61 | 15 | user-defined base types, casts and conversions (64), user-defined aggregates and operators (61), SQL functions (20), composite types (16), C functions (15), COMMENT (6), geometric types (5), unclassified (4), arrays (2), domains (1) |  |
| create_schema | B | B | 30 | 6 | 24 | 0 | roles and privileges (24) |  |
| create_index | B | B | 708 | 398 | 155 | 155 (80) | EXPLAIN output (80), functions only for types outside Tier A (75), physical storage and maintenance (63), geometric types (62), arrays (59), partitioning (31), SQL functions (15), PL/pgSQL (12), table inheritance (12), GiST, SP-GiST, BRIN and hash indexes (9), roles and privileges (8), COMMENT (6), materialized views (5), GIN indexes (5), full-text search (5), ranges (4), planner statistics (3), extended statistics (2), row versions (ctid, xmin and the like) (2), replica identity and logical replication (1) |  |
| create_index_spgist | C | B | 202 | 62 | 65 | 75 (71) | geometric types (109), EXPLAIN output (71), functions only for types outside Tier A (43), window functions (24), GiST, SP-GiST, BRIN and hash indexes (4) |  |
| create_view | B | B | 343 | 288 | 48 | 7 (5) | composite types (21), SQL functions (14), updatable views (14), PL/pgSQL (12), arrays (6), geometric types (6), EXPLAIN output (5), COMMENT (3), rules (2), server and database settings (2), C functions (2) |  |
| index_including | B | B | 137 | 46 | 81 | 10 (3) | geometric types (75), arrays (10), GiST, SP-GiST, BRIN and hash indexes (5), planner statistics (4), EXPLAIN output (3), GIN indexes (1), access methods (1), physical storage and maintenance (1) |  |
| index_including_gist | C | B | 52 | 17 | 24 | 11 (3) | geometric types (34), GiST, SP-GiST, BRIN and hash indexes (7), functions only for types outside Tier A (5), EXPLAIN output (3), physical storage and maintenance (1) |  |
| create_aggregate | B | B | 60 | 3 | 57 | 0 | user-defined aggregates and operators (43), SQL functions (13), arrays (6), COMMENT (6), composite types (3) |  |
| create_function_sql | B | B | 168 | 52 | 113 | 3 (3) | SQL functions (105), arrays (10), roles and privileges (7), partitioning (4), EXPLAIN output (3), table inheritance (1), user-defined aggregates and operators (1) |  |
| create_cast | B | B | 24 | 1 | 21 | 2 | user-defined aggregates and operators (21), user-defined base types, casts and conversions (21), SQL functions (10), C functions (2) |  |
| constraints | B | B | 607 | 388 | 213 | 6 | deferrable constraints (75), table inheritance (67), partitioning (65), COMMENT (13), domains (10), geometric types (10), roles and privileges (8), GiST, SP-GiST, BRIN and hash indexes (4), arrays (2), row versions (ctid, xmin and the like) (1), physical storage and maintenance (1) |  |
| triggers | B | B | 1041 | 214 | 826 | 1 | triggers (670), partitioning (309), table inheritance (150), SQL functions (103), PL/pgSQL (64), updatable views (36), roles and privileges (14), rules (8), MERGE (7), deferrable constraints (7), COMMENT (3), C functions (1) |  |
| select | B | B | 87 | 70 | 6 | 11 (11) | EXPLAIN output (11), SQL functions (4), partitioning (3), table inheritance (1) |  |
| inherit | B | B | 934 | 380 | 477 | 77 (75) | table inheritance (368), partitioning (188), EXPLAIN output (75), arrays (48), transaction ID and WAL position types (40), roles and privileges (22), composite types (7), geometric types (6), SQL functions (5), triggers (4), GiST, SP-GiST, BRIN and hash indexes (2), PL/pgSQL (1) |  |
| typed_table | B | B | 36 | 2 | 34 | 0 | composite types (33), SQL functions (4), enums (3), table inheritance (1) |  |
| vacuum | C | B | 328 | 189 | 113 | 26 | partitioning (82), table inheritance (38), arrays (17), geometric types (17), roles and privileges (15), physical storage and maintenance (15), server statistics views (7), GiST, SP-GiST, BRIN and hash indexes (4), SQL functions (3), GIN indexes (1) |  |
| drop_if_exists | B | B | 161 | 33 | 119 | 9 | user-defined aggregates and operators (27), full-text search (16), SQL functions (15), user-defined base types, casts and conversions (13), unclassified (13), roles and privileges (12), triggers (10), rules (9), composite types (8), PL/pgSQL (7), extensions and foreign data wrappers (7), domains (6), arrays (2), collations (2), access methods (2), materialized views (1) |  |
| updatable_views | B | B | 1109 | 421 | 618 | 70 (33) | updatable views (455), roles and privileges (116), MERGE (99), triggers (67), rules (48), SQL functions (44), arrays (37), PL/pgSQL (34), EXPLAIN output (33), table inheritance (32), row versions (ctid, xmin and the like) (30), partitioning (26), generated columns (12), physical storage and maintenance (7), composite types (5), window functions (2) |  |
| roleattributes | B | B | 80 | 32 | 48 | 0 | roles and privileges (48) |  |
| create_am | C | C | 143 | 71 | 22 | 50 (3) | access methods (42), partitioning (28), table inheritance (15), geometric types (10), materialized views (8), extensions and foreign data wrappers (4), functions only for types outside Tier A (4), EXPLAIN output (3), FILTER and WITHIN GROUP (2), arrays (2), user-defined aggregates and operators (1), user-defined base types, casts and conversions (1), lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (1) | create_index |
| hash_func | B | B | 43 | 5 | 38 | 0 | bit string types (34), composite types (8), arrays (5), enums (3), network address types (3), ranges (2), JSON and JSONB (1), roles and privileges (1), time with time zone type (1), transaction ID and WAL position types (1) |  |
| errors | B | B | 87 | 72 | 15 | 0 | user-defined aggregates and operators (8), arrays (3), transaction ID and WAL position types (3), SQL functions (1), grouping sets (1), composite types (1), rules (1) |  |
| infinite_recurse | B | B | 8 | 6 | 2 | 0 | SQL functions (2) |  |
| sanity_check | B | B | 3 | 2 | 1 | 0 | arrays (1) |  |
| select_into | B | B | 67 | 44 | 13 | 10 (10) | EXPLAIN output (10), roles and privileges (9), SQL functions (2), PL/pgSQL (1), cursors (1) |  |
| select_distinct | B | B | 101 | 84 | 2 | 15 (15) | EXPLAIN output (15), PL/pgSQL (4), SQL functions (4) |  |
| select_distinct_on | A | A | 23 | 16 | 0 | 7 (7) | EXPLAIN output (7) |  |
| select_implicit | A | A | 44 | 44 | 0 | 0 |  |  |
| select_having | A | A | 23 | 23 | 0 | 0 |  |  |
| subselect | B | B | 356 | 199 | 58 | 99 (99) | EXPLAIN output (99), composite types (25), SQL functions (21), arrays (15), PL/pgSQL (13), partitioning (7), rules (6), functions only for types outside Tier A (6), updatable views (4), cursors (3), window functions (2), JSON and JSONB (2), table inheritance (2), transaction ID and WAL position types (2), user-defined aggregates and operators (1) |  |
| union | B | B | 198 | 133 | 21 | 44 (44) | EXPLAIN output (44), arrays (15), bit string types (10), table inheritance (6), SQL functions (5), PL/pgSQL (4), composite types (4), transaction ID and WAL position types (1) |  |
| case | B | B | 64 | 46 | 15 | 3 (3) | SQL functions (9), domains (9), PL/pgSQL (8), arrays (6), EXPLAIN output (3), enums (2), user-defined aggregates and operators (2) |  |
| join | B | B | 925 | 599 | 42 | 284 (283) | EXPLAIN output (283), partitioning (25), SQL functions (24), composite types (14), PL/pgSQL (12), table inheritance (11), arrays (7), rules (6), grouping sets (3), functions only for types outside Tier A (3), JSON and JSONB (1), planner statistics (1), TABLESAMPLE (1), extended statistics (1), row versions (ctid, xmin and the like) (1) | create_misc, subselect |
| aggregates | B | B | 556 | 305 | 185 | 66 (65) | EXPLAIN output (65), user-defined aggregates and operators (64), FILTER and WITHIN GROUP (56), arrays (53), composite types (19), table inheritance (12), PL/pgSQL (11), SQL functions (11), functions only for types outside Tier A (8), partitioning (4), bit string types (4), deferrable constraints (2), physical storage and maintenance (1) | create_aggregate |
| transactions | B | B | 434 | 392 | 39 | 3 | cursors (23), SQL functions (17), PL/pgSQL (9), row versions (ctid, xmin and the like) (3) |  |
| random | B | B | 48 | 32 | 16 | 0 | PL/pgSQL (10), SQL functions (10), FILTER and WITHIN GROUP (6) |  |
| portals | B | B | 354 | 126 | 223 | 5 (5) | cursors (207), SQL functions (10), table inheritance (6), rules (5), EXPLAIN output (5), arrays (4), updatable views (2) | join |
| arrays | B | B | 519 | 57 | 462 | 0 | arrays (449), functions only for types outside Tier A (43), composite types (19), SQL functions (6), unclassified (4), geometric types (3), transaction ID and WAL position types (3), PL/pgSQL (2), enums (1) |  |
| btree_index | B | B | 135 | 94 | 13 | 28 (25) | EXPLAIN output (25), arrays (14), SQL functions (3), physical storage and maintenance (3), partitioning (2), PL/pgSQL (1) |  |
| hash_index | C | C | 102 | 80 | 5 | 17 (1) | GiST, SP-GiST, BRIN and hash indexes (11), cursors (5), physical storage and maintenance (5), EXPLAIN output (1) |  |
| update | B | B | 289 | 67 | 213 | 9 (2) | partitioning (132), triggers (77), table inheritance (56), row-level security (30), unclassified (29), roles and privileges (21), composite types (17), SQL functions (11), PL/pgSQL (7), transaction ID and WAL position types (7), row versions (ctid, xmin and the like) (7), updatable views (5), user-defined aggregates and operators (2), EXPLAIN output (2) |  |
| delete | A | A | 10 | 10 | 0 | 0 |  |  |
| namespace | B | B | 42 | 36 | 4 | 2 | PL/pgSQL (4), SQL functions (4), materialized views (2), physical storage and maintenance (2) |  |
| prepared_xacts | C | C | 101 | 63 | 3 | 35 | two-phase commit (29), lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (6), cursors (3) |  |
| brin | C | C | 77 | 29 | 12 | 36 (3) | GiST, SP-GiST, BRIN and hash indexes (25), ranges (16), time with time zone type (8), bit string types (8), network address types (8), geometric types (8), transaction ID and WAL position types (8), row versions (ctid, xmin and the like) (8), SQL functions (3), EXPLAIN output (3), PL/pgSQL (2), arrays (2), physical storage and maintenance (1) |  |
| gin | B | B | 59 | 11 | 37 | 11 (7) | arrays (40), functions only for types outside Tier A (21), EXPLAIN output (7), PL/pgSQL (4), SQL functions (4), GIN indexes (3), GiST, SP-GiST, BRIN and hash indexes (3), JSON and JSONB (2), physical storage and maintenance (1) |  |
| gist | C | B | 69 | 13 | 27 | 29 (13) | geometric types (48), functions only for types outside Tier A (24), GiST, SP-GiST, BRIN and hash indexes (14), EXPLAIN output (13), ranges (6), network address types (6), arrays (2), physical storage and maintenance (2) |  |
| spgist | C | B | 32 | 4 | 18 | 10 (1) | geometric types (19), GiST, SP-GiST, BRIN and hash indexes (7), domains (6), physical storage and maintenance (2), EXPLAIN output (1), functions only for types outside Tier A (1) |  |
| privileges | B | B | 1398 | 445 | 891 | 62 (12) | roles and privileges (645), SQL functions (76), large objects (63), domains (55), composite types (53), user-defined aggregates and operators (35), PL/pgSQL (26), lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (23), bit string types (21), partitioning (20), physical storage and maintenance (19), materialized views (16), arrays (15), table inheritance (14), EXPLAIN output (12), MERGE (11), user-defined base types, casts and conversions (9), updatable views (6), functions only for types outside Tier A (5), server statistics views (4), GiST, SP-GiST, BRIN and hash indexes (3), triggers (2), row-level security (2), deferrable constraints (1), C functions (1) |  |
| init_privs | B | B | 4 | 1 | 3 | 0 | roles and privileges (3) |  |
| security_label | B | B | 28 | 8 | 20 | 0 | roles and privileges (16), SQL functions (2), domains (2) |  |
| collate | B | B | 149 | 98 | 47 | 4 (4) | collations (22), user-defined aggregates and operators (20), domains (13), arrays (9), SQL functions (5), EXPLAIN output (4), transaction ID and WAL position types (2), functions only for types outside Tier A (2) |  |
| matview | B | B | 189 | 46 | 128 | 15 (15) | materialized views (125), EXPLAIN output (15), roles and privileges (12), geometric types (7), PL/pgSQL (6), SQL functions (6), server and database settings (1) |  |
| lock | C | C | 134 | 66 | 25 | 43 | lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (41), roles and privileges (22), updatable views (6), table inheritance (3), SQL functions (2), C functions (2) |  |
| replica_identity | C | C | 75 | 38 | 16 | 21 | deferrable constraints (26), replica identity and logical replication (20), partitioning (7), GiST, SP-GiST, BRIN and hash indexes (1) |  |
| rowsecurity | B | B | 1226 | 188 | 934 | 104 (98) | row-level security (690), roles and privileges (407), SQL functions (183), PL/pgSQL (162), EXPLAIN output (99), partitioning (62), table inheritance (57), updatable views (50), MERGE (18), user-defined aggregates and operators (15), cursors (14), composite types (12), generated columns (12), row versions (ctid, xmin and the like) (6), arrays (5), planner statistics (2), TABLESAMPLE (2) |  |
| object_address | B | B | 85 | 13 | 60 | 12 | arrays (35), roles and privileges (8), replica identity and logical replication (6), extensions and foreign data wrappers (6), triggers (5), user-defined aggregates and operators (5), full-text search (4), PL/pgSQL (3), SQL functions (3), row-level security (3), materialized views (1), enums (1), domains (1), composite types (1), partitioning (1), user-defined base types, casts and conversions (1), extended statistics (1) |  |
| tablesample | B | B | 58 | 7 | 46 | 5 (5) | TABLESAMPLE (35), cursors (14), EXPLAIN output (5), partitioning (4), table inheritance (2), updatable views (1) |  |
| groupingsets | B | B | 218 | 44 | 122 | 52 (50) | grouping sets (169), EXPLAIN output (50), PL/pgSQL (10), SQL functions (10), bit string types (9), transaction ID and WAL position types (9), window functions (6), arrays (6), FILTER and WITHIN GROUP (3), physical storage and maintenance (2), functions only for types outside Tier A (2) |  |
| drop_operator | B | B | 12 | 0 | 8 | 4 | user-defined aggregates and operators (8), row versions (ctid, xmin and the like) (4) |  |
| password | B | B | 53 | 15 | 38 | 0 | roles and privileges (38) |  |
| identity | B | B | 288 | 189 | 94 | 5 | partitioning (66), table inheritance (42), updatable views (8), MERGE (6), roles and privileges (5), physical storage and maintenance (5), composite types (3) |  |
| generated_stored | B | B | 468 | 56 | 405 | 7 (6) | generated columns (378), table inheritance (60), partitioning (48), triggers (29), composite types (14), SQL functions (13), rules (10), updatable views (9), domains (8), roles and privileges (8), EXPLAIN output (6), ranges (4), PL/pgSQL (3), MERGE (2), extended statistics (2), window functions (1), row versions (ctid, xmin and the like) (1) |  |
| join_hash | B | B | 279 | 222 | 22 | 35 (26) | EXPLAIN output (26), PL/pgSQL (20), SQL functions (20), physical storage and maintenance (9), table inheritance (4), JSON and JSONB (1) |  |
| brin_bloom | C | C | 40 | 6 | 11 | 23 (2) | GiST, SP-GiST, BRIN and hash indexes (21), time with time zone type (11), network address types (11), transaction ID and WAL position types (11), PL/pgSQL (2), arrays (2), EXPLAIN output (2) |  |
| brin_multi | C | C | 172 | 112 | 9 | 51 (11) | GiST, SP-GiST, BRIN and hash indexes (32), network address types (16), time with time zone type (12), transaction ID and WAL position types (12), row versions (ctid, xmin and the like) (12), EXPLAIN output (11), PL/pgSQL (2), window functions (2), arrays (2) |  |
| create_table_like | B | B | 205 | 113 | 76 | 16 | generated columns (43), table inheritance (15), COMMENT (15), extended statistics (10), extensions and foreign data wrappers (9), physical storage and maintenance (7), geometric types (3), composite types (2), arrays (1), partitioning (1), functions only for types outside Tier A (1) |  |
| alter_generic | B | B | 336 | 39 | 286 | 11 | user-defined aggregates and operators (153), roles and privileges (90), full-text search (46), server and database settings (32), user-defined base types, casts and conversions (31), SQL functions (21), extended statistics (16), extensions and foreign data wrappers (10), network address types (2), arrays (1), C functions (1) |  |
| alter_operator | B | B | 65 | 14 | 50 | 1 | user-defined aggregates and operators (39), SQL functions (8), roles and privileges (4), user-defined base types, casts and conversions (2), bit string types (1), C functions (1) |  |
| misc | B | B | 69 | 36 | 28 | 5 | SQL functions (33), composite types (30), C functions (5) |  |
| async | C | C | 11 | 0 | 0 | 11 | LISTEN and NOTIFY (11) |  |
| dbsize | A | A | 25 | 25 | 0 | 0 |  |  |
| merge | B | B | 572 | 307 | 255 | 10 (8) | MERGE (98), triggers (88), partitioning (52), SQL functions (28), PL/pgSQL (26), roles and privileges (21), table inheritance (18), row-level security (11), EXPLAIN output (8), materialized views (3), updatable views (2), arrays (2), transaction ID and WAL position types (2), row versions (ctid, xmin and the like) (2) |  |
| misc_functions | B | C | 148 | 26 | 54 | 68 | SQL functions (51), C functions (32), physical storage and maintenance (31), roles and privileges (22), PL/pgSQL (15), arrays (10), EXPLAIN output (4), transaction ID and WAL position types (3), server statistics views (3), geometric types (2), user-defined base types, casts and conversions (1), tablespaces (1), replica identity and logical replication (1) |  |
| sysviews | B | C | 29 | 16 | 4 | 9 | server statistics views (7), FILTER and WITHIN GROUP (2), cursors (2), arrays (1), two-phase commit (1), lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (1) |  |
| tsrf | B | B | 74 | 49 | 18 | 7 (7) | arrays (9), functions only for types outside Tier A (8), EXPLAIN output (7), grouping sets (6), window functions (4), user-defined aggregates and operators (2) |  |
| tid | C | C | 41 | 18 | 4 | 19 | row versions (ctid, xmin and the like) (19), materialized views (3), partitioning (1) |  |
| tidscan | C | C | 49 | 14 | 7 | 28 (3) | row versions (ctid, xmin and the like) (24), EXPLAIN output (13), cursors (12), arrays (5), lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (1) |  |
| tidrangescan | C | C | 45 | 8 | 5 | 32 | row versions (ctid, xmin and the like) (32), EXPLAIN output (13), cursors (6) |  |
| collate.utf8 | B | B | 61 | 7 | 54 | 0 | collations (54), user-defined aggregates and operators (9) |  |
| collate.icu.utf8 | B | B | 681 | 97 | 534 | 50 (50) | collations (554), user-defined aggregates and operators (419), partitioning (98), EXPLAIN output (50), arrays (34), table inheritance (34), domains (26), SQL functions (15), PL/pgSQL (11), JSON and JSONB (8), window functions (7), ranges (6), functions only for types outside Tier A (5), composite types (4), roles and privileges (4), generated columns (3), COMMENT (1), server and database settings (1) |  |
| incremental_sort | C | B | 120 | 71 | 11 | 38 (37) | EXPLAIN output (37), PL/pgSQL (10), SQL functions (10), JSON and JSONB (4), geometric types (4), functions only for types outside Tier A (2), GiST, SP-GiST, BRIN and hash indexes (1) |  |
| create_role | B | B | 144 | 18 | 126 | 0 | roles and privileges (125), COMMENT (5), arrays (2), transaction ID and WAL position types (2) |  |
| without_overlaps | B | B | 674 | 85 | 586 | 3 | ranges (588), partitioning (74), table inheritance (23), functions only for types outside Tier A (22), domains (6), composite types (2), GiST, SP-GiST, BRIN and hash indexes (2), replica identity and logical replication (1) |  |
| generated_virtual | B | B | 489 | 60 | 421 | 8 (7) | generated columns (395), partitioning (59), table inheritance (58), triggers (29), composite types (12), rules (10), updatable views (9), SQL functions (8), domains (7), roles and privileges (7), EXPLAIN output (7), cursors (4), PL/pgSQL (3), window functions (3), grouping sets (2), ranges (2), MERGE (2), extended statistics (2), row versions (ctid, xmin and the like) (1) | generated_stored |
| rules | B | B | 633 | 317 | 314 | 2 (2) | rules (275), updatable views (42), table inheritance (25), SQL functions (11), roles and privileges (10), partitioning (8), arrays (6), MERGE (3), COMMENT (3), triggers (2), EXPLAIN output (2) |  |
| psql | B | B | 1390 | 1020 | 335 | 35 (1) | roles and privileges (61), SQL functions (59), user-defined aggregates and operators (53), full-text search (28), partitioning (24), user-defined base types, casts and conversions (19), extensions and foreign data wrappers (16), other psql listings (15), PL/pgSQL (12), unclassified (12), domains (10), composite types (10), materialized views (9), COMMENT (8), replica identity and logical replication (8), collations (7), extended statistics (7), server and database settings (7), table inheritance (6), access methods (5), event triggers (4), tablespaces (4), updatable views (2), arrays (1), large objects (1), EXPLAIN output (1), C functions (1) | subselect |
| psql_crosstab | B | B | 32 | 29 | 3 | 0 | window functions (3) |  |
| psql_pipeline | B | B | 363 | 347 | 12 | 4 | deferrable constraints (12), physical storage and maintenance (2), lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (2) |  |
| amutils | C | C | 10 | 3 | 1 | 6 | physical storage and maintenance (6), arrays (5), functions only for types outside Tier A (5) |  |
| stats_ext | C | B | 878 | 161 | 708 | 9 (4) | SQL functions (389), PL/pgSQL (385), extended statistics (183), arrays (57), roles and privileges (54), user-defined aggregates and operators (24), generated columns (22), row-level security (15), table inheritance (14), transaction ID and WAL position types (10), partitioning (9), updatable views (6), extensions and foreign data wrappers (5), EXPLAIN output (4), materialized views (2), planner statistics (2), COMMENT (2), JSON and JSONB (1), ranges (1), composite types (1), XML (1), TABLESAMPLE (1) | amutils, subselect |
| collate.linux.utf8 | B | B | 213 | 45 | 168 | 0 | collations (144), user-defined aggregates and operators (17), SQL functions (15), domains (15), PL/pgSQL (11), arrays (6), ranges (6), functions only for types outside Tier A (5), composite types (4), roles and privileges (4), COMMENT (1), server and database settings (1) |  |
| collate.windows.win1252 | C | B | 180 | 36 | 144 | 0 | collations (119), user-defined aggregates and operators (16), SQL functions (15), domains (14), PL/pgSQL (12), arrays (6), ranges (6), functions only for types outside Tier A (5), composite types (4), roles and privileges (4), COMMENT (1), server and database settings (1) |  |
| select_parallel | C | B | 250 | 129 | 44 | 77 (48) | EXPLAIN output (48), SQL functions (31), physical storage and maintenance (25), PL/pgSQL (17), roles and privileges (12), table inheritance (12), arrays (9), partitioning (4), server statistics views (4), updatable views (2), geometric types (2), window functions (1), user-defined aggregates and operators (1), functions only for types outside Tier A (1) | create_misc |
| write_parallel | B | B | 22 | 13 | 5 | 4 (4) | materialized views (6), EXPLAIN output (4) |  |
| vacuum_parallel | C | C | 15 | 13 | 0 | 2 | physical storage and maintenance (2) |  |
| maintain_every | B | B | 16 | 11 | 5 | 0 | roles and privileges (4), table inheritance (1) |  |
| publication | C | C | 781 | 254 | 134 | 393 | replica identity and logical replication (393), partitioning (95), generated columns (47), table inheritance (28), roles and privileges (27), arrays (8), SQL functions (7), user-defined aggregates and operators (5), deferrable constraints (5), PL/pgSQL (4), enums (4), MERGE (4), collations (3), XML (3), composite types (1), COMMENT (1), row versions (ctid, xmin and the like) (1), functions only for types outside Tier A (1) |  |
| subscription | C | C | 179 | 17 | 33 | 129 | replica identity and logical replication (123), roles and privileges (32), server statistics views (6), SQL functions (3), COMMENT (1) |  |
| select_views | B | B | 52 | 13 | 28 | 11 (8) | SQL functions (20), updatable views (20), PL/pgSQL (19), roles and privileges (12), EXPLAIN output (8), geometric types (2), physical storage and maintenance (2), C functions (1) | create_view |
| portals_p2 | B | B | 41 | 2 | 39 | 0 | cursors (39) |  |
| foreign_key | B | B | 1267 | 671 | 595 | 1 (1) | partitioning (478), table inheritance (292), deferrable constraints (95), network address types (25), triggers (9), roles and privileges (8), arrays (3), rules (3), COMMENT (3), PL/pgSQL (1), SQL functions (1), EXPLAIN output (1) |  |
| cluster | C | B | 205 | 142 | 32 | 31 (6) | partitioning (23), physical storage and maintenance (23), roles and privileges (15), table inheritance (11), EXPLAIN output (6), window functions (3), row versions (ctid, xmin and the like) (2) |  |
| dependency | B | B | 68 | 18 | 50 | 0 | roles and privileges (46), PL/pgSQL (1), SQL functions (1), ranges (1), enums (1), composite types (1) |  |
| guc | B | B | 222 | 181 | 35 | 6 | SQL functions (18), arrays (11), PL/pgSQL (8), roles and privileges (3), LISTEN and NOTIFY (3), server and database settings (2), server statistics views (2), cursors (1), C functions (1) |  |
| bitmapops | A | A | 12 | 12 | 0 | 0 |  |  |
| combocid | C | C | 62 | 49 | 1 | 12 | row versions (ctid, xmin and the like) (12), cursors (2) |  |
| tsearch | B | B | 453 | 42 | 392 | 19 (9) | full-text search (410), functions only for types outside Tier A (12), arrays (9), EXPLAIN output (9), GiST, SP-GiST, BRIN and hash indexes (9), triggers (8), GIN indexes (3), physical storage and maintenance (1) |  |
| tsdicts | B | B | 131 | 3 | 128 | 0 | full-text search (128), arrays (71), user-defined aggregates and operators (18) |  |
| foreign_data | C | C | 624 | 76 | 139 | 409 | extensions and foreign data wrappers (407), roles and privileges (183), partitioning (46), table inheritance (32), triggers (13), COMMENT (8), SQL functions (6), arrays (6), planner statistics (4), physical storage and maintenance (4), rules (3), server and database settings (3), PL/pgSQL (1), composite types (1), EXPLAIN output (1), tablespaces (1), C functions (1) | foreign_key |
| window | B | B | 400 | 19 | 329 | 52 (49) | window functions (356), EXPLAIN output (49), time with time zone type (37), SQL functions (25), user-defined aggregates and operators (11), FILTER and WITHIN GROUP (4), arrays (4), C functions (3), money type (1) |  |
| xmlmap | B | B | 40 | 3 | 37 | 0 | XML (31), domains (8), PL/pgSQL (4), time with time zone type (3), cursors (2) |  |
| functional_deps | A | A | 40 | 40 | 0 | 0 |  |  |
| advisory_lock | C | C | 38 | 9 | 0 | 29 | lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (29) |  |
| indirect_toast | C | B | 31 | 18 | 11 | 2 | triggers (10), SQL functions (4), C functions (2), PL/pgSQL (1) |  |
| equivclass | C | B | 96 | 22 | 39 | 35 (24) | user-defined aggregates and operators (64), user-defined base types, casts and conversions (59), EXPLAIN output (24), SQL functions (11), C functions (11), roles and privileges (9), row-level security (8) |  |
| json | B | B | 469 | 14 | 455 | 0 | JSON and JSONB (442), arrays (191), composite types (109), domains (91), full-text search (36), planner statistics (1), functions only for types outside Tier A (1) |  |
| jsonb | B | B | 1090 | 42 | 1044 | 4 (3) | JSON and JSONB (1026), arrays (375), composite types (133), domains (105), functions only for types outside Tier A (78), full-text search (36), GIN indexes (4), EXPLAIN output (3), planner statistics (1), physical storage and maintenance (1) |  |
| json_encoding | B | B | 47 | 5 | 42 | 0 | JSON and JSONB (42) |  |
| jsonpath | B | B | 224 | 0 | 224 | 0 | JSON and JSONB (224), arrays (1), functions only for types outside Tier A (1) |  |
| jsonpath_encoding | B | B | 35 | 5 | 30 | 0 | JSON and JSONB (30) |  |
| jsonb_jsonpath | B | B | 836 | 12 | 824 | 0 | JSON and JSONB (824), arrays (1), functions only for types outside Tier A (1) |  |
| sqljson | B | B | 242 | 17 | 198 | 27 (25) | JSON and JSONB (207), EXPLAIN output (25), window functions (12), SQL functions (11), user-defined base types, casts and conversions (8), PL/pgSQL (6), updatable views (6), enums (6), user-defined aggregates and operators (6), arrays (4), domains (3), composite types (2), C functions (2), unclassified (2) |  |
| sqljson_queryfuncs | B | B | 318 | 7 | 311 | 0 | JSON and JSONB (295), domains (40), arrays (27), composite types (14), bit string types (10), time with time zone type (5), enums (4), SQL functions (3), ranges (3), geometric types (3), functions only for types outside Tier A (3), PL/pgSQL (2), window functions (1), table inheritance (1) |  |
| sqljson_jsontable | B | B | 131 | 15 | 109 | 7 (7) | JSON and JSONB (98), domains (17), updatable views (11), EXPLAIN output (7), arrays (5), composite types (3), bit string types (1) |  |
| plancache | B | B | 97 | 75 | 18 | 4 (4) | PL/pgSQL (11), SQL functions (11), partitioning (7), table inheritance (6), EXPLAIN output (4) |  |
| limit | B | B | 86 | 42 | 37 | 7 (7) | cursors (37), EXPLAIN output (7) |  |
| plpgsql | B | B | 941 | 98 | 839 | 4 (4) | SQL functions (528), PL/pgSQL (478), triggers (298), arrays (91), composite types (51), ranges (16), domains (10), partitioning (5), EXPLAIN output (4), geometric types (3), cursors (3), COMMENT (3), planner statistics (2), table inheritance (2), user-defined base types, casts and conversions (1) |  |
| copy2 | B | B | 290 | 167 | 123 | 0 | triggers (67), row-level security (20), SQL functions (15), arrays (12), PL/pgSQL (11), roles and privileges (11), domains (6), composite types (6), user-defined aggregates and operators (2), user-defined base types, casts and conversions (2), window functions (1) | create_type |
| temp | B | B | 211 | 156 | 42 | 13 | SQL functions (18), partitioning (13), two-phase commit (11), PL/pgSQL (9), table inheritance (9), domains (2), cursors (2), composite types (1), user-defined aggregates and operators (1), physical storage and maintenance (1), lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (1) |  |
| domain | B | B | 486 | 45 | 439 | 2 (2) | domains (406), arrays (104), composite types (95), SQL functions (49), PL/pgSQL (30), ranges (4), rules (4), COMMENT (2), EXPLAIN output (2), deferrable constraints (1), unclassified (1) |  |
| rangefuncs | B | B | 428 | 109 | 302 | 17 (17) | SQL functions (271), composite types (121), arrays (57), PL/pgSQL (33), functions only for types outside Tier A (24), EXPLAIN output (17), cursors (14), JSON and JSONB (7), triggers (5), ranges (5), geometric types (2), rules (2) |  |
| prepare | B | B | 33 | 26 | 7 | 0 | arrays (7) |  |
| conversion | B | B | 68 | 19 | 46 | 3 | SQL functions (36), PL/pgSQL (33), user-defined base types, casts and conversions (9), roles and privileges (4), COMMENT (3), C functions (3) |  |
| truncate | B | B | 193 | 124 | 69 | 0 | partitioning (32), table inheritance (31), SQL functions (11), triggers (11), PL/pgSQL (9) |  |
| alter_table | B | B | 1749 | 1013 | 629 | 107 (6) | partitioning (264), table inheritance (176), composite types (100), transaction ID and WAL position types (58), physical storage and maintenance (40), geometric types (37), SQL functions (31), row versions (ctid, xmin and the like) (31), lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) (31), enums (30), network address types (23), server and database settings (23), COMMENT (20), domains (17), roles and privileges (16), arrays (15), PL/pgSQL (14), triggers (11), user-defined aggregates and operators (11), rules (9), full-text search (8), planner statistics (8), deferrable constraints (8), JSON and JSONB (7), updatable views (6), EXPLAIN output (6), GiST, SP-GiST, BRIN and hash indexes (4), replica identity and logical replication (3), user-defined base types, casts and conversions (2), extended statistics (2) | create_table, create_view |
| sequence | B | B | 265 | 223 | 40 | 2 | roles and privileges (33), COMMENT (3), arrays (2), server and database settings (2), physical storage and maintenance (2) |  |
| polymorphism | B | B | 426 | 10 | 416 | 0 | SQL functions (300), arrays (144), user-defined aggregates and operators (98), ranges (69), geometric types (7), PL/pgSQL (4), planner statistics (4), window functions (2) |  |
| rowtypes | B | B | 237 | 79 | 144 | 14 (14) | composite types (125), geometric types (17), JSON and JSONB (14), EXPLAIN output (14), SQL functions (13), arrays (7), table inheritance (5), functions only for types outside Tier A (2) |  |
| returning | B | B | 145 | 69 | 54 | 22 (6) | rules (32), table inheritance (24), row versions (ctid, xmin and the like) (16), updatable views (13), partitioning (13), SQL functions (11), EXPLAIN output (10), triggers (6), composite types (6), PL/pgSQL (2) |  |
| largeobject | B | B | 151 | 52 | 99 | 0 | large objects (93), bit string types (8), roles and privileges (6), COMMENT (2), PL/pgSQL (1), unclassified (1) |  |
| with | B | B | 307 | 174 | 117 | 16 (16) | rules (56), SEARCH and CYCLE (41), triggers (28), EXPLAIN output (16), arrays (6), table inheritance (6), updatable views (4), MERGE (4), SQL functions (3), window functions (3), PL/pgSQL (2), bit string types (1), geometric types (1) | create_misc |
| xml | B | B | 281 | 41 | 234 | 6 (6) | XML (237), arrays (27), EXPLAIN output (6), updatable views (2), PL/pgSQL (1) |  |
| partition_join | B | B | 614 | 49 | 430 | 135 (135) | partitioning (565), table inheritance (277), EXPLAIN output (135), TABLESAMPLE (2) |  |
| partition_prune | B | B | 780 | 146 | 378 | 256 (255) | partitioning (575), EXPLAIN output (255), table inheritance (208), arrays (33), SQL functions (31), PL/pgSQL (30), updatable views (14), grouping sets (10), composite types (8), enums (7), user-defined aggregates and operators (6), ranges (5), MERGE (3), cursors (3), window functions (1), physical storage and maintenance (1) |  |
| reloptions | C | B | 66 | 36 | 17 | 13 | arrays (17), physical storage and maintenance (13) |  |
| hash_part | B | B | 29 | 16 | 13 | 0 | arrays (6), partitioning (6), JSON and JSONB (4), table inheritance (3) |  |
| indexing | B | B | 646 | 196 | 418 | 32 (3) | partitioning (435), table inheritance (127), ranges (31), GiST, SP-GiST, BRIN and hash indexes (23), arrays (14), SQL functions (4), physical storage and maintenance (4), EXPLAIN output (3), replica identity and logical replication (2), GIN indexes (1), functions only for types outside Tier A (1) |  |
| partition_aggregate | B | B | 137 | 17 | 76 | 44 (41) | partitioning (120), EXPLAIN output (41), table inheritance (23), arrays (3), physical storage and maintenance (3), grouping sets (1) |  |
| partition_info | B | B | 73 | 50 | 23 | 0 | partitioning (20), table inheritance (13), materialized views (2) |  |
| tuplesort | B | B | 108 | 54 | 36 | 18 (6) | cursors (30), row versions (ctid, xmin and the like) (8), EXPLAIN output (6), physical storage and maintenance (4), unclassified (4), FILTER and WITHIN GROUP (2), arrays (2) |  |
| explain | C | B | 60 | 19 | 41 | 0 | PL/pgSQL (36), SQL functions (36), partitioning (5), table inheritance (4), JSON and JSONB (3), arrays (2) |  |
| memoize | C | B | 73 | 49 | 22 | 2 (2) | PL/pgSQL (14), SQL functions (14), partitioning (8), table inheritance (4), EXPLAIN output (2) |  |
| stats | C | C | 483 | 256 | 20 | 207 (9) | server statistics views (187), SQL functions (17), PL/pgSQL (13), EXPLAIN output (9), physical storage and maintenance (6), COMMENT (3), GiST, SP-GiST, BRIN and hash indexes (3), tablespaces (2), arrays (1) | stats_ext |
| predicate | C | B | 42 | 18 | 2 | 22 (22) | EXPLAIN output (22), table inheritance (2) |  |
| numa | C | C | 7 | 5 | 0 | 2 | server statistics views (2) |  |
| compression | C | C | 102 | 50 | 15 | 37 | physical storage and maintenance (37), partitioning (10), table inheritance (7), materialized views (5), SQL functions (3), arrays (1) |  |
| compression_pglz | C | C | 21 | 3 | 2 | 16 | SQL functions (18), C functions (16) |  |
| oidjoins | B | B | 1 | 0 | 1 | 0 | PL/pgSQL (1) |  |
| event_trigger | B | B | 230 | 67 | 136 | 27 | event triggers (72), SQL functions (29), PL/pgSQL (25), roles and privileges (24), physical storage and maintenance (22), partitioning (14), row-level security (10), triggers (7), composite types (6), table inheritance (5), arrays (4), materialized views (3), extensions and foreign data wrappers (3), user-defined aggregates and operators (2), COMMENT (2), access methods (2) |  |
| event_trigger_login | B | B | 14 | 8 | 6 | 0 | event triggers (4), SQL functions (2), PL/pgSQL (1), roles and privileges (1) |  |
| fast_default | B | B | 275 | 141 | 121 | 13 (5) | SQL functions (49), PL/pgSQL (41), arrays (36), triggers (33), domains (15), extensions and foreign data wrappers (8), generated columns (6), table inheritance (6), EXPLAIN output (5), event triggers (3), window functions (1) |  |
| tablespace | C | C | 261 | 127 | 51 | 83 | tablespaces (64), partitioning (51), table inheritance (21), physical storage and maintenance (19), roles and privileges (10), materialized views (6), arrays (1) |  |
| numeric_big | A | A | 552 | 552 | 0 | 0 |  |  |
| reindex_catalog | C | C | 20 | 3 | 0 | 17 | physical storage and maintenance (17) |  |

## Features

| Feature | Tier | In the plan | Tests | Statements |
|---|---|---|---|---|
| core SQL | A | yes | 232 | 45709 |
| PL/pgSQL | B | yes | 90 | 1915 |
| SQL functions | B | yes | 110 | 3359 |
| triggers | B | yes | 29 | 1529 |
| updatable views | B | yes | 27 | 740 |
| materialized views | B | yes | 17 | 202 |
| window functions | B | yes | 24 | 449 |
| FILTER and WITHIN GROUP | B | yes | 7 | 75 |
| grouping sets | B | yes | 7 | 192 |
| arrays | B | yes | 105 | 2756 |
| JSON and JSONB | B | yes | 27 | 3256 |
| ranges | B | yes | 24 | 1604 |
| enums | B | yes | 14 | 204 |
| domains | B | yes | 33 | 982 |
| composite types | B | yes | 57 | 1239 |
| GIN indexes | B | yes | 7 | 18 |
| full-text search | B | yes | 13 | 956 |
| collations | B | yes | 8 | 905 |
| partitioning | B | yes | 57 | 4796 |
| MERGE | B | yes | 12 | 257 |
| generated columns | B | yes | 9 | 918 |
| roles and privileges | B | yes | 63 | 2415 |
| row-level security | B | yes | 9 | 789 |
| planner statistics | B | yes | 12 | 68 |
| table inheritance | B | no | 67 | 2889 |
| time with time zone type | B | no | 12 | 176 |
| bit string types | B | no | 15 | 239 |
| money type | B | no | 4 | 119 |
| network address types | B | no | 12 | 305 |
| geometric types | B | no | 42 | 976 |
| XML | B | no | 4 | 272 |
| transaction ID and WAL position types | B | no | 23 | 310 |
| cursors | B | no | 22 | 427 |
| rules | B | no | 20 | 541 |
| user-defined aggregates and operators | B | no | 43 | 1355 |
| user-defined base types, casts and conversions | B | no | 19 | 292 |
| COMMENT | B | no | 28 | 129 |
| deferrable constraints | B | no | 10 | 232 |
| TABLESAMPLE | B | no | 5 | 41 |
| SEARCH and CYCLE | B | no | 1 | 41 |
| large objects | B | no | 3 | 157 |
| event triggers | B | no | 4 | 83 |
| extended statistics | B | no | 10 | 226 |
| server and database settings | B | no | 12 | 79 |
| other psql listings | B | no | 2 | 17 |
| EXPLAIN output | C | yes | 93 | 2102 |
| row versions (ctid, xmin and the like) | C | yes | 25 | 228 |
| GiST, SP-GiST, BRIN and hash indexes | C | yes | 35 | 217 |
| access methods | C | yes | 5 | 52 |
| tablespaces | C | yes | 6 | 73 |
| physical storage and maintenance | C | yes | 47 | 429 |
| server statistics views | C | yes | 9 | 222 |
| replica identity and logical replication | C | yes | 10 | 558 |
| two-phase commit | C | yes | 3 | 41 |
| lock waits (LOCK TABLE, NOWAIT, SKIP LOCKED, advisory locks) | C | yes | 11 | 140 |
| LISTEN and NOTIFY | C | yes | 2 | 14 |
| C functions | C | yes | 27 | 140 |
| extensions and foreign data wrappers | C | yes | 11 | 479 |
| functions only for types outside Tier A | B | yes | 43 | 842 |
| unclassified | B | yes | 13 | 79 |

## What the Tier A tests contain

Without `test_setup`. This is for finding things that no rule in `testkit/features.toml` knows.

- Statements: `AlterTableStmt` `CopyStmt` `CreateStmt` `CreateTableAsStmt` `DeleteStmt` `DropStmt` `ExecuteStmt` `ExplainStmt` `IndexStmt` `InsertStmt` `PrepareStmt` `SelectStmt` `TransactionStmt` `TruncateStmt` `VacuumStmt` `VariableSetStmt` `ViewStmt`

- Types: `bool` `bpchar` `bytea` `char` `date` `float4` `float8` `int2` `int2vector` `int4` `int8` `interval` `numeric` `oid` `oidvector` `regnamespace` `regtype` `serial` `text` `time` `timestamp` `timestamptz` `varchar`

- Functions: `abs` `age` `booleq` `boolne` `char_length` `convert_from` `count` `date_add` `date_bin` `date_part` `date_subtract` `date_trunc` `exp` `extract` `float8` `floor` `gcd` `generate_series` `getdatabaseencoding` `is_normalized` `isfinite` `lcm` `ln` `log` `lower` `make_date` `make_time` `make_timestamp` `make_timestamptz` `max` `md5` `min` `normalize` `now` `pg_get_viewdef` `pg_input_error_info` `pg_input_is_valid` `pg_size_bytes` `pg_size_pretty` `pg_sleep` `position` `pow` `random` `repeat` `round` `sqrt` `sum` `timezone` `to_char` `to_timestamp` `trim_scale` `unicode_assigned` `unicode_version` `upper`

- Operators: `#` `%` `&` `*` `+` `-` `/` `<` `<<` `<=` `<>` `=` `>` `>=` `>>` `BETWEEN` `^` `|` `||` `~`

- Collations: `C`

- System tables and views: `pg_attribute` `pg_class` `pg_constraint` `pg_depend` `pg_index` `pg_shdepend`

- Settings: `client_encoding` `datestyle` `enable_hashagg` `enable_indexscan` `enable_seqscan` `timezone` `work_mem`

- Options: `analyze` `autovacuum_enabled` `costs` `encoding` `force_quote` `format` `freeze` `header`

- psql commands: `\;` `\copy` `\endif` `\getenv` `\gset` `\if` `\pset` `\quit` `\set` `\x`

- Parts of the parse tree: `A_Expr` `A_Expr.kind` `A_Expr.kind=AEXPR_BETWEEN` `A_Expr.kind=AEXPR_IN` `A_Expr.kind=AEXPR_OP` `A_Expr.lexpr` `A_Expr.name` `A_Expr.rexpr` `A_Expr.rexpr_list_end` `A_Expr.rexpr_list_start` `A_Star` `AlterTableCmd` `AlterTableCmd.behavior` `AlterTableCmd.behavior=DROP_RESTRICT` `AlterTableCmd.def` `AlterTableCmd.name` `AlterTableCmd.subtype` `AlterTableStmt` `AlterTableStmt.cmds` `AlterTableStmt.objtype` `AlterTableStmt.objtype=OBJECT_TABLE` `AlterTableStmt.relation` `BoolExpr` `BoolExpr.args` `BoolExpr.boolop` `BoolExpr.boolop=AND_EXPR` `BoolExpr.boolop=NOT_EXPR` `BoolExpr.boolop=OR_EXPR` `Boolean` `Boolean.boolval` `BooleanTest` `BooleanTest.arg` `BooleanTest.booltesttype` `BooleanTest.booltesttype=IS_FALSE` `BooleanTest.booltesttype=IS_NOT_FALSE` `BooleanTest.booltesttype=IS_NOT_TRUE` `BooleanTest.booltesttype=IS_NOT_UNKNOWN` `BooleanTest.booltesttype=IS_TRUE` `BooleanTest.booltesttype=IS_UNKNOWN` `CollateClause` `CollateClause.arg` `CollateClause.collname` `ColumnDef` `ColumnDef.colname` `ColumnDef.constraints` `ColumnDef.is_local` `ColumnDef.typeName` `ColumnRef` `ColumnRef.fields` `CommonTableExpr` `CommonTableExpr.aliascolnames` `CommonTableExpr.ctematerialized` `CommonTableExpr.ctename` `CommonTableExpr.ctequery` `Constraint` `Constraint.conname` `Constraint.contype` `Constraint.contype=CONSTR_DEFAULT` `Constraint.contype=CONSTR_NOTNULL` `Constraint.contype=CONSTR_PRIMARY` `Constraint.contype=CONSTR_UNIQUE` `Constraint.initially_valid` `Constraint.is_enforced` `Constraint.keys` `Constraint.raw_expr` `CopyStmt` `CopyStmt.filename` `CopyStmt.is_from` `CopyStmt.options` `CopyStmt.query` `CopyStmt.relation` `CreateStmt` `CreateStmt.oncommit` `CreateStmt.oncommit=ONCOMMIT_NOOP` `CreateStmt.options` `CreateStmt.relation` `CreateStmt.tableElts` `CreateTableAsStmt` `CreateTableAsStmt.into` `CreateTableAsStmt.objtype` `CreateTableAsStmt.objtype=OBJECT_TABLE` `CreateTableAsStmt.query` `DefElem` `DefElem.arg` `DefElem.defaction` `DefElem.defaction=DEFELEM_UNSPEC` `DefElem.defname` `DeleteStmt` `DeleteStmt.relation` `DeleteStmt.whereClause` `DropStmt` `DropStmt.behavior` `DropStmt.behavior=DROP_RESTRICT` `DropStmt.objects` `DropStmt.removeType` `DropStmt.removeType=OBJECT_TABLE` `DropStmt.removeType=OBJECT_VIEW` `ExecuteStmt` `ExecuteStmt.name` `ExplainStmt` `ExplainStmt.options` `ExplainStmt.query` `FuncCall` `FuncCall.agg_distinct` `FuncCall.agg_star` `FuncCall.args` `FuncCall.funcformat` `FuncCall.funcformat=COERCE_EXPLICIT_CALL` `FuncCall.funcformat=COERCE_SQL_SYNTAX` `FuncCall.funcname` `IndexElem` `IndexElem.name` `IndexElem.nulls_ordering` `IndexElem.nulls_ordering=SORTBY_NULLS_DEFAULT` `IndexElem.ordering` `IndexElem.ordering=SORTBY_DEFAULT` `IndexStmt` `IndexStmt.accessMethod` `IndexStmt.idxname` `IndexStmt.indexParams` `IndexStmt.relation` `IndexStmt.unique` `InsertStmt` `InsertStmt.cols` `InsertStmt.override` `InsertStmt.override=OVERRIDING_NOT_SET` `InsertStmt.relation` `InsertStmt.selectStmt` `IntoClause` `IntoClause.onCommit` `IntoClause.onCommit=ONCOMMIT_NOOP` `IntoClause.rel` `JoinExpr` `JoinExpr.jointype` `JoinExpr.jointype=JOIN_INNER` `JoinExpr.jointype=JOIN_LEFT` `JoinExpr.larg` `JoinExpr.quals` `JoinExpr.rarg` `JoinExpr.usingClause` `List` `List.items` `LockingClause` `LockingClause.strength` `LockingClause.strength=LCS_FORUPDATE` `LockingClause.waitPolicy` `NullTest` `NullTest.arg` `NullTest.nulltesttype` `NullTest.nulltesttype=IS_NOT_NULL` `PrepareStmt` `PrepareStmt.name` `PrepareStmt.query` `RangeFunction` `RangeFunction.alias` `RangeFunction.functions` `RangeSubselect` `RangeSubselect.alias` `RangeSubselect.subquery` `RangeVar` `RangeVar.alias` `RangeVar.inh` `RangeVar.relname` `RangeVar.relpersistence` `ResTarget` `ResTarget.name` `ResTarget.val` `SQLValueFunction` `SQLValueFunction.op` `SQLValueFunction.op=SVFOP_CURRENT_DATE` `SQLValueFunction.typmod` `SelectStmt` `SelectStmt.distinctClause` `SelectStmt.fromClause` `SelectStmt.groupClause` `SelectStmt.havingClause` `SelectStmt.intoClause` `SelectStmt.larg` `SelectStmt.limitCount` `SelectStmt.limitOption` `SelectStmt.limitOption=LIMIT_OPTION_COUNT` `SelectStmt.limitOption=LIMIT_OPTION_DEFAULT` `SelectStmt.lockingClause` `SelectStmt.op` `SelectStmt.op=SETOP_NONE` `SelectStmt.op=SETOP_UNION` `SelectStmt.rarg` `SelectStmt.sortClause` `SelectStmt.targetList` `SelectStmt.valuesLists` `SelectStmt.whereClause` `SelectStmt.withClause` `SortBy` `SortBy.node` `SortBy.sortby_dir` `SortBy.sortby_dir=SORTBY_DEFAULT` `SortBy.sortby_dir=SORTBY_DESC` `SortBy.sortby_dir=SORTBY_USING` `SortBy.sortby_nulls` `SortBy.sortby_nulls=SORTBY_NULLS_DEFAULT` `SortBy.useOp` `String` `String.sval` `SubLink` `SubLink.subLinkType` `SubLink.subLinkType=ANY_SUBLINK` `SubLink.subselect` `SubLink.testexpr` `TransactionStmt` `TransactionStmt.kind` `TransactionStmt.kind=TRANS_STMT_BEGIN` `TransactionStmt.kind=TRANS_STMT_COMMIT` `TruncateStmt` `TruncateStmt.behavior` `TruncateStmt.behavior=DROP_RESTRICT` `TruncateStmt.relations` `TypeCast` `TypeCast.arg` `TypeCast.typeName` `TypeName` `TypeName.names` `TypeName.typemod` `TypeName.typmods` `VacuumRelation` `VacuumRelation.relation` `VacuumStmt` `VacuumStmt.is_vacuumcmd` `VacuumStmt.options` `VacuumStmt.rels` `VariableSetStmt` `VariableSetStmt.args` `VariableSetStmt.is_local` `VariableSetStmt.jumble_args` `VariableSetStmt.kind` `VariableSetStmt.kind=VAR_RESET` `VariableSetStmt.kind=VAR_SET_VALUE` `VariableSetStmt.name` `ViewStmt` `ViewStmt.query` `ViewStmt.view` `ViewStmt.withCheckOption` `ViewStmt.withCheckOption=NO_CHECK_OPTION` `alias` `alias.aliasname` `alias.colnames` `items` `withClause` `withClause.ctes`

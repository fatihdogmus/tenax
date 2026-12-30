# Adapted from src/test/isolation/specs/drop-index-concurrently-1.spec of PostgreSQL 18.6.
# DROP INDEX CONCURRENTLY
#
# This test shows that the concurrent write behaviour works correctly
# with the expected output being 2 rows at the READ COMMITTED and READ
# UNCOMMITTED transaction isolation levels, and 1 row at the other
# transaction isolation levels.  We ensure this is the case by checking
# the returned rows in an index scan plan and a seq scan plan.

setup { CREATE TABLE test_dc(id serial primary key, data int); INSERT INTO test_dc(data) SELECT * FROM generate_series(1, 100); CREATE INDEX test_dc_data ON test_dc(data); }
teardown { DROP TABLE test_dc; }

session s1
step begin { BEGIN ISOLATION LEVEL READ COMMITTED; }
step prepi { PREPARE getrow_idxscan AS SELECT * FROM test_dc WHERE data = 34 ORDER BY id,data; }
step preps { PREPARE getrow_seqscan AS SELECT * FROM test_dc WHERE data = 34 ORDER BY id,data; }
step disableseq { SET enable_seqscan = false; }
step enableseq { SET enable_seqscan = true; }
step selecti { EXECUTE getrow_idxscan; }
step selects { EXECUTE getrow_seqscan; }
step end { COMMIT; }
teardown { DEALLOCATE ALL; }

session s2
step b2 { BEGIN ISOLATION LEVEL READ COMMITTED; }
step select2 { SELECT * FROM test_dc WHERE data = 34 ORDER BY id,data; }
step insert2 { INSERT INTO test_dc(data) SELECT * FROM generate_series(1, 100); }
step end2 { COMMIT; }

session s3
step drop { DROP INDEX CONCURRENTLY test_dc_data; }

session final
step final { SELECT 'row' AS tbl, id::text AS v1, data::text AS v2 FROM test_dc WHERE data = 34 UNION ALL SELECT 'count', count(*)::text, NULL::text FROM test_dc WHERE data = 34 UNION ALL SELECT 'index', count(*)::text, NULL::text FROM pg_class WHERE relname = 'test_dc_data' ORDER BY 1, 2, 3; }

permutation b2 begin prepi preps disableseq enableseq select2 drop insert2 end2 selecti selects end final

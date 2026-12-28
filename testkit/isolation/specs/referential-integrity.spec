# Adapted from src/test/isolation/specs/referential-integrity.spec of PostgreSQL 18.6.
# Referential Integrity test
#
# The assumption here is that the application code issuing the SELECT
# to test for the presence or absence of a related record would do the
# right thing -- this script doesn't include that logic.
#
# Any overlap between the transactions must cause a serialization failure.

setup { CREATE TABLE a (i int PRIMARY KEY); CREATE TABLE b (a_id int); INSERT INTO a VALUES (1); }
teardown { DROP TABLE a, b; }

session s1
step b1 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step rx1 { SELECT i FROM a WHERE i = 1; }
step wy1 { INSERT INTO b VALUES (1); }
step c1 { COMMIT; }

session s2
step b2 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step rx2 { SELECT i FROM a WHERE i = 1; }
step ry2 { SELECT a_id FROM b WHERE a_id = 1; }
step wx2 { DELETE FROM a WHERE i = 1; }
step c2 { COMMIT; }

session final
step final { SELECT 'a' AS tbl, i::text AS v1 FROM a UNION ALL SELECT 'b', a_id::text FROM b ORDER BY 1, 2; }

permutation b1 b2 rx1 wy1 c1 rx2 ry2 wx2 c2 final
permutation b1 b2 rx1 wy1 rx2 c1 ry2 wx2 c2 final
permutation b1 b2 rx1 wy1 rx2 ry2 c1 wx2 c2 final
permutation b1 b2 rx1 wy1 rx2 ry2 wx2 c1 c2 final
permutation b1 b2 rx1 wy1 rx2 ry2 wx2 c2 c1 final
permutation b1 b2 rx1 rx2 wy1 c1 ry2 wx2 c2 final
permutation b1 b2 rx1 rx2 wy1 ry2 c1 wx2 c2 final
permutation b1 b2 rx1 rx2 wy1 ry2 wx2 c1 c2 final
permutation b1 b2 rx1 rx2 wy1 ry2 wx2 c2 c1 final
permutation b1 b2 rx1 rx2 ry2 wy1 c1 wx2 c2 final
permutation b1 b2 rx1 rx2 ry2 wy1 wx2 c1 c2 final
permutation b1 b2 rx1 rx2 ry2 wy1 wx2 c2 c1 final
permutation b1 b2 rx1 rx2 ry2 wx2 wy1 c1 c2 final
permutation b1 b2 rx1 rx2 ry2 wx2 wy1 c2 c1 final
permutation b1 b2 rx1 rx2 ry2 wx2 c2 wy1 c1 final
permutation b1 b2 rx2 rx1 wy1 c1 ry2 wx2 c2 final
permutation b1 b2 rx2 rx1 wy1 ry2 c1 wx2 c2 final
permutation b1 b2 rx2 rx1 wy1 ry2 wx2 c1 c2 final
permutation b1 b2 rx2 rx1 wy1 ry2 wx2 c2 c1 final
permutation b1 b2 rx2 rx1 ry2 wy1 c1 wx2 c2 final
permutation b1 b2 rx2 rx1 ry2 wy1 wx2 c1 c2 final
permutation b1 b2 rx2 rx1 ry2 wy1 wx2 c2 c1 final
permutation b1 b2 rx2 rx1 ry2 wx2 wy1 c1 c2 final
permutation b1 b2 rx2 rx1 ry2 wx2 wy1 c2 c1 final
permutation b1 b2 rx2 rx1 ry2 wx2 c2 wy1 c1 final
permutation b1 b2 rx2 ry2 rx1 wy1 c1 wx2 c2 final
permutation b1 b2 rx2 ry2 rx1 wy1 wx2 c1 c2 final
permutation b1 b2 rx2 ry2 rx1 wy1 wx2 c2 c1 final
permutation b1 b2 rx2 ry2 rx1 wx2 wy1 c1 c2 final
permutation b1 b2 rx2 ry2 rx1 wx2 wy1 c2 c1 final
permutation b1 b2 rx2 ry2 rx1 wx2 c2 wy1 c1 final
permutation b1 b2 rx2 ry2 wx2 rx1 wy1 c1 c2 final
permutation b1 b2 rx2 ry2 wx2 rx1 wy1 c2 c1 final
permutation b1 b2 rx2 ry2 wx2 rx1 c2 wy1 c1 final
permutation b1 b2 rx2 ry2 wx2 c2 rx1 wy1 c1 final

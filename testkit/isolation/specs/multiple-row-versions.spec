# Adapted from src/test/isolation/specs/multiple-row-versions.spec of PostgreSQL 18.6.
# Multiple Row Versions test
#
# This test is designed to cover some code paths which only occur with
# four or more transactions interacting with particular timings.
#
# Due to long permutation setup time, we are only testing one specific
# permutation, which should get a serialization error.

setup { CREATE TABLE t (id int NOT NULL PRIMARY KEY, txt text); INSERT INTO t (id) SELECT x FROM generate_series(1, 1000) a(x); }
teardown { DROP TABLE t; }

session s1
step b1 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step rx1 { SELECT * FROM t WHERE id = 1000; }
# delay until after T3 commits
step wz1 { UPDATE t SET txt = 'a' WHERE id = 1; }
step c1 { COMMIT; }

session s2
step b2 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step wx2 { UPDATE t SET txt = 'b' WHERE id = 1000; }
step c2 { COMMIT; }

session s3
step b3 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step wx3 { UPDATE t SET txt = 'c' WHERE id = 1000; }
step ry3 { SELECT * FROM t WHERE id = 500; }
# delay until after T4 commits
step c3 { COMMIT; }

session s4
step b4 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step wy4 { UPDATE t SET txt = 'd' WHERE id = 500; }
step rz4 { SELECT * FROM t WHERE id = 1; }
step c4 { COMMIT; }

session final
step final { SELECT * FROM t WHERE txt IS NOT NULL ORDER BY id; }

permutation b1 b2 b3 b4 rx1 wx2 c2 wx3 ry3 wy4 rz4 c4 c3 wz1 c1 final

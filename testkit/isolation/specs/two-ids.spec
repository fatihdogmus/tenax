# Adapted from src/test/isolation/specs/two-ids.spec of PostgreSQL 18.6.
# Two IDs test
#
# Small, simple test showing read-only anomalies.
#
# There are only four permutations which must cause a serialization failure.
# Required failure cases are where s2 overlaps both s1 and s3, but s1
# commits before s3 executes its first SELECT.
#
# If s3 were declared READ ONLY there would be no false positives.
# With s3 defaulting to READ WRITE, we currently expect 12 false
# positives.  Further work dealing with de facto READ ONLY transactions
# may be able to reduce or eliminate those false positives.

setup { create table D1 (id int not null); create table D2 (id int not null); insert into D1 values (1); insert into D2 values (1); }
teardown { DROP TABLE D1, D2; }

session s1
step b1 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step wx1 { update D1 set id = id + 1; }
step c1 { COMMIT; }

session s2
step b2 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step rxwy2 { update D2 set id = (select id+1 from D1); }
step c2 { COMMIT; }

session s3
step b3 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step ry3 { select id from D2; }
step c3 { COMMIT; }

session final
step final { SELECT 'D1' AS tbl, id::text AS v1 FROM D1 UNION ALL SELECT 'D2', id::text FROM D2 ORDER BY 1, 2; }

permutation b1 b2 b3 wx1 c1 rxwy2 c2 ry3 c3 final
permutation b1 b2 b3 wx1 c1 rxwy2 ry3 c2 c3 final
permutation b1 b2 b3 wx1 c1 rxwy2 ry3 c3 c2 final
permutation b1 b2 b3 wx1 c1 ry3 rxwy2 c2 c3 final
permutation b1 b2 b3 wx1 c1 ry3 rxwy2 c3 c2 final
permutation b1 b2 b3 wx1 c1 ry3 c3 rxwy2 c2 final
permutation b1 b2 b3 wx1 rxwy2 c1 c2 ry3 c3 final
permutation b1 b2 b3 wx1 rxwy2 c1 ry3 c2 c3 final
permutation b1 b2 b3 wx1 rxwy2 c1 ry3 c3 c2 final
permutation b1 b2 b3 wx1 rxwy2 c2 c1 ry3 c3 final
permutation b1 b2 b3 wx1 rxwy2 c2 ry3 c1 c3 final
permutation b1 b2 b3 wx1 rxwy2 c2 ry3 c3 c1 final
permutation b1 b2 b3 wx1 rxwy2 ry3 c1 c2 c3 final
permutation b1 b2 b3 wx1 rxwy2 ry3 c1 c3 c2 final
permutation b1 b2 b3 wx1 rxwy2 ry3 c2 c1 c3 final
permutation b1 b2 b3 wx1 rxwy2 ry3 c2 c3 c1 final
permutation b1 b2 b3 wx1 rxwy2 ry3 c3 c1 c2 final
permutation b1 b2 b3 wx1 rxwy2 ry3 c3 c2 c1 final
permutation b1 b2 b3 wx1 ry3 c1 rxwy2 c2 c3 final
permutation b1 b2 b3 wx1 ry3 c1 rxwy2 c3 c2 final
permutation b1 b2 b3 wx1 ry3 c1 c3 rxwy2 c2 final
permutation b1 b2 b3 wx1 ry3 rxwy2 c1 c2 c3 final
permutation b1 b2 b3 wx1 ry3 rxwy2 c1 c3 c2 final
permutation b1 b2 b3 wx1 ry3 rxwy2 c2 c1 c3 final
permutation b1 b2 b3 wx1 ry3 rxwy2 c2 c3 c1 final
permutation b1 b2 b3 wx1 ry3 rxwy2 c3 c1 c2 final
permutation b1 b2 b3 wx1 ry3 rxwy2 c3 c2 c1 final
permutation b1 b2 b3 wx1 ry3 c3 c1 rxwy2 c2 final
permutation b1 b2 b3 wx1 ry3 c3 rxwy2 c1 c2 final
permutation b1 b2 b3 wx1 ry3 c3 rxwy2 c2 c1 final
permutation b1 b2 b3 rxwy2 wx1 c1 c2 ry3 c3 final
permutation b1 b2 b3 rxwy2 wx1 c1 ry3 c2 c3 final
permutation b1 b2 b3 rxwy2 wx1 c1 ry3 c3 c2 final
permutation b1 b2 b3 rxwy2 wx1 c2 c1 ry3 c3 final
permutation b1 b2 b3 rxwy2 wx1 c2 ry3 c1 c3 final
permutation b1 b2 b3 rxwy2 wx1 c2 ry3 c3 c1 final
permutation b1 b2 b3 rxwy2 wx1 ry3 c1 c2 c3 final
permutation b1 b2 b3 rxwy2 wx1 ry3 c1 c3 c2 final
permutation b1 b2 b3 rxwy2 wx1 ry3 c2 c1 c3 final
permutation b1 b2 b3 rxwy2 wx1 ry3 c2 c3 c1 final
permutation b1 b2 b3 rxwy2 wx1 ry3 c3 c1 c2 final
permutation b1 b2 b3 rxwy2 wx1 ry3 c3 c2 c1 final
permutation b1 b2 b3 rxwy2 c2 wx1 c1 ry3 c3 final
permutation b1 b2 b3 rxwy2 c2 wx1 ry3 c1 c3 final
permutation b1 b2 b3 rxwy2 c2 wx1 ry3 c3 c1 final
permutation b1 b2 b3 rxwy2 c2 ry3 wx1 c1 c3 final
permutation b1 b2 b3 rxwy2 c2 ry3 wx1 c3 c1 final
permutation b1 b2 b3 rxwy2 c2 ry3 c3 wx1 c1 final
permutation b1 b2 b3 rxwy2 ry3 wx1 c1 c2 c3 final
permutation b1 b2 b3 rxwy2 ry3 wx1 c1 c3 c2 final
permutation b1 b2 b3 rxwy2 ry3 wx1 c2 c1 c3 final
permutation b1 b2 b3 rxwy2 ry3 wx1 c2 c3 c1 final
permutation b1 b2 b3 rxwy2 ry3 wx1 c3 c1 c2 final
permutation b1 b2 b3 rxwy2 ry3 wx1 c3 c2 c1 final
permutation b1 b2 b3 rxwy2 ry3 c2 wx1 c1 c3 final
permutation b1 b2 b3 rxwy2 ry3 c2 wx1 c3 c1 final
permutation b1 b2 b3 rxwy2 ry3 c2 c3 wx1 c1 final
permutation b1 b2 b3 rxwy2 ry3 c3 wx1 c1 c2 final
permutation b1 b2 b3 rxwy2 ry3 c3 wx1 c2 c1 final
permutation b1 b2 b3 rxwy2 ry3 c3 c2 wx1 c1 final
permutation b1 b2 b3 ry3 wx1 c1 rxwy2 c2 c3 final
permutation b1 b2 b3 ry3 wx1 c1 rxwy2 c3 c2 final
permutation b1 b2 b3 ry3 wx1 c1 c3 rxwy2 c2 final
permutation b1 b2 b3 ry3 wx1 rxwy2 c1 c2 c3 final
permutation b1 b2 b3 ry3 wx1 rxwy2 c1 c3 c2 final
permutation b1 b2 b3 ry3 wx1 rxwy2 c2 c1 c3 final
permutation b1 b2 b3 ry3 wx1 rxwy2 c2 c3 c1 final
permutation b1 b2 b3 ry3 wx1 rxwy2 c3 c1 c2 final
permutation b1 b2 b3 ry3 wx1 rxwy2 c3 c2 c1 final
permutation b1 b2 b3 ry3 wx1 c3 c1 rxwy2 c2 final
permutation b1 b2 b3 ry3 wx1 c3 rxwy2 c1 c2 final
permutation b1 b2 b3 ry3 wx1 c3 rxwy2 c2 c1 final
permutation b1 b2 b3 ry3 rxwy2 wx1 c1 c2 c3 final
permutation b1 b2 b3 ry3 rxwy2 wx1 c1 c3 c2 final
permutation b1 b2 b3 ry3 rxwy2 wx1 c2 c1 c3 final
permutation b1 b2 b3 ry3 rxwy2 wx1 c2 c3 c1 final
permutation b1 b2 b3 ry3 rxwy2 wx1 c3 c1 c2 final
permutation b1 b2 b3 ry3 rxwy2 wx1 c3 c2 c1 final
permutation b1 b2 b3 ry3 rxwy2 c2 wx1 c1 c3 final
permutation b1 b2 b3 ry3 rxwy2 c2 wx1 c3 c1 final
permutation b1 b2 b3 ry3 rxwy2 c2 c3 wx1 c1 final
permutation b1 b2 b3 ry3 rxwy2 c3 wx1 c1 c2 final
permutation b1 b2 b3 ry3 rxwy2 c3 wx1 c2 c1 final
permutation b1 b2 b3 ry3 rxwy2 c3 c2 wx1 c1 final
permutation b1 b2 b3 ry3 c3 wx1 c1 rxwy2 c2 final
permutation b1 b2 b3 ry3 c3 wx1 rxwy2 c1 c2 final
permutation b1 b2 b3 ry3 c3 wx1 rxwy2 c2 c1 final
permutation b1 b2 b3 ry3 c3 rxwy2 wx1 c1 c2 final
permutation b1 b2 b3 ry3 c3 rxwy2 wx1 c2 c1 final
permutation b1 b2 b3 ry3 c3 rxwy2 c2 wx1 c1 final

# Adapted from src/test/isolation/specs/partial-index.spec of PostgreSQL 18.6.
# Partial Index test
#
# Make sure that an update which moves a row out of a partial index
# is handled correctly.  In early versions, an attempt at optimization
# broke this behavior, allowing anomalies.
#
# Any overlap between the transactions must cause a serialization failure.

setup { create table test_t (id integer, val1 text, val2 integer); create index test_idx on test_t(id) where val2 = 1; insert into test_t (select generate_series(0, 100), 'a', 2); insert into test_t (select generate_series(0, 10), 'a', 1); }
teardown { DROP TABLE test_t; }

session s1
step b1 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step rxy1 { select * from test_t where val2 = 1 order by id; }
step wx1 { update test_t set val2 = 2 where val2 = 1 and id = 10; }
step c1 { COMMIT; }

session s2
step b2 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step wy2 { update test_t set val2 = 2 where val2 = 1 and id = 9; }
step rxy2 { select * from test_t where val2 = 1 order by id; }
step c2 { COMMIT; }

session final
step final { select * from test_t where id in (9, 10) order by id, val2; }

permutation b1 b2 rxy1 wx1 c1 wy2 rxy2 c2 final
permutation b1 b2 rxy1 wx1 wy2 c1 rxy2 c2 final
permutation b1 b2 rxy1 wx1 wy2 rxy2 c1 c2 final
permutation b1 b2 rxy1 wx1 wy2 rxy2 c2 c1 final
permutation b1 b2 rxy1 wy2 wx1 c1 rxy2 c2 final
permutation b1 b2 rxy1 wy2 wx1 rxy2 c1 c2 final
permutation b1 b2 rxy1 wy2 wx1 rxy2 c2 c1 final
permutation b1 b2 rxy1 wy2 rxy2 wx1 c1 c2 final
permutation b1 b2 rxy1 wy2 rxy2 wx1 c2 c1 final
permutation b1 b2 rxy1 wy2 rxy2 c2 wx1 c1 final
permutation b1 b2 wy2 rxy1 wx1 c1 rxy2 c2 final
permutation b1 b2 wy2 rxy1 wx1 rxy2 c1 c2 final
permutation b1 b2 wy2 rxy1 wx1 rxy2 c2 c1 final
permutation b1 b2 wy2 rxy1 rxy2 wx1 c1 c2 final
permutation b1 b2 wy2 rxy1 rxy2 wx1 c2 c1 final
permutation b1 b2 wy2 rxy1 rxy2 c2 wx1 c1 final
permutation b1 b2 wy2 rxy2 rxy1 wx1 c1 c2 final
permutation b1 b2 wy2 rxy2 rxy1 wx1 c2 c1 final
permutation b1 b2 wy2 rxy2 rxy1 c2 wx1 c1 final
permutation b1 b2 wy2 rxy2 c2 rxy1 wx1 c1 final

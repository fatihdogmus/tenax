# The runner kills isolationtester in the middle of the second permutation.

setup { CREATE TABLE slow (value int); }
teardown { DROP TABLE slow; }

session t1
step t1_begin { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t1_sleep { SELECT pg_sleep(60); }
step t1_commit { COMMIT; }

session final
step final { SELECT * FROM slow; }

permutation t1_begin t1_commit final
permutation t1_begin t1_sleep t1_commit final

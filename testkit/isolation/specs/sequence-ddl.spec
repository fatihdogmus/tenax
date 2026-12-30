# Adapted from src/test/isolation/specs/sequence-ddl.spec of PostgreSQL 18.6.
# Test sequence usage and concurrent sequence DDL

setup { CREATE SEQUENCE seq1; }
teardown { DROP SEQUENCE seq1; }

session s1
step b1 { BEGIN ISOLATION LEVEL READ COMMITTED; }
step s1alter { ALTER SEQUENCE seq1 MAXVALUE 10; }
step s1alter2 { ALTER SEQUENCE seq1 MAXVALUE 20; }
step s1restart { ALTER SEQUENCE seq1 RESTART WITH 5; }
step s1commit { COMMIT; }

session s2
step s2begin { BEGIN ISOLATION LEVEL READ COMMITTED; }
step s2nv { SELECT nextval('seq1') FROM generate_series(1, 15); }
step s2commit { COMMIT; }

session final
step final { SELECT last_value, is_called FROM seq1; }

permutation b1 s1alter s1commit s2nv final

# Prior to PG10, the s2nv step would see the uncommitted s1alter
# change, but now it waits.
permutation b1 s1alter s2nv s1commit final

# Prior to PG10, the s2nv step would see the uncommitted s1restart
# change, but now it waits.
permutation b1 s1restart s2nv s1commit final

# In contrast to ALTER setval() is non-transactional, so it doesn't
# have to wait.
permutation b1 s1restart s2nv s1commit final

# nextval doesn't release lock until transaction end, so s1alter2 has
# to wait for s2commit.
permutation b1 s2begin s2nv s1alter2 s2commit s1commit final

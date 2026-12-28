# Adapted from src/test/isolation/specs/insert-conflict-do-nothing.spec of PostgreSQL 18.6.
# INSERT...ON CONFLICT DO NOTHING test
#
# This test tries to expose problems with the interaction between concurrent
# sessions during INSERT...ON CONFLICT DO NOTHING.
#
# The convention here is that session 1 always ends up inserting, and session 2
# always ends up doing nothing.

setup { CREATE TABLE ints (key int primary key, val text); }
teardown { DROP TABLE ints; }

session s1
step b1 { BEGIN ISOLATION LEVEL READ COMMITTED; }
step donothing1 { INSERT INTO ints(key, val) VALUES(1, 'donothing1') ON CONFLICT DO NOTHING; }
step c1 { COMMIT; }
step a1 { ROLLBACK; }

session s2
step b2 { BEGIN ISOLATION LEVEL READ COMMITTED; }
step donothing2 { INSERT INTO ints(key, val) VALUES(1, 'donothing2') ON CONFLICT DO NOTHING; }
step select2 { SELECT * FROM ints ORDER BY key, val; }
step c2 { COMMIT; }

session final
step final { SELECT * FROM ints ORDER BY key, val; }

# Regular case where one session block-waits on another to determine if it
# should proceed with an insert or do nothing.
permutation b1 b2 donothing1 donothing2 c1 select2 c2 final
permutation b1 b2 donothing1 donothing2 a1 select2 c2 final

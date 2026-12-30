# Adapted from src/test/isolation/specs/insert-conflict-do-update-2.spec of PostgreSQL 18.6.
# INSERT...ON CONFLICT DO UPDATE test
#
# This test shows a plausible scenario in which the user might wish to UPDATE a
# value that is also constrained by the unique index that is the arbiter of
# whether the alternative path should be taken.

setup { CREATE TABLE upsert (key text not null, payload text); CREATE UNIQUE INDEX ON upsert(lower(key)) INCLUDE (payload); }
teardown { DROP TABLE upsert; }

session s1
step b1 { BEGIN ISOLATION LEVEL READ COMMITTED; }
step insert1 { INSERT INTO upsert(key, payload) VALUES('FooFoo', 'insert1') ON CONFLICT (lower(key)) DO UPDATE set key = EXCLUDED.key, payload = upsert.payload || ' updated by insert1'; }
step c1 { COMMIT; }
step a1 { ROLLBACK; }

session s2
step b2 { BEGIN ISOLATION LEVEL READ COMMITTED; }
step insert2 { INSERT INTO upsert(key, payload) VALUES('FOOFOO', 'insert2') ON CONFLICT (lower(key)) DO UPDATE set key = EXCLUDED.key, payload = upsert.payload || ' updated by insert2'; }
step select2 { SELECT * FROM upsert ORDER BY key, payload; }
step c2 { COMMIT; }

session final
step final { SELECT * FROM upsert ORDER BY key, payload; }

# One session (session 2) block-waits on another (session 1) to determine if it
# should proceed with an insert or update.  The user can still usefully UPDATE
# a column constrained by a unique index, as the example illustrates.
permutation b1 b2 insert1 insert2 c1 select2 c2 final
permutation b1 b2 insert1 insert2 a1 select2 c2 final

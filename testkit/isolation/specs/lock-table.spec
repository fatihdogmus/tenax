# Tenax's own spec, not one of PostgreSQL's: LOCK TABLE, for which nobody waits in Tenax.
# PostgreSQL makes the one that conflicts wait, so every permutation is one that it can run.
# Tenax fails the transaction that commits later with 40001 instead.
# schema_changes.toml says which writers must fail.

setup { CREATE TABLE lt (a int4 NOT NULL); CREATE TABLE lu (a int4 NOT NULL); INSERT INTO lt VALUES (1), (2); }
teardown { DROP TABLE lt, lu; }

session s1
step b1 { BEGIN ISOLATION LEVEL READ COMMITTED; }
step l1 { LOCK TABLE lt IN EXCLUSIVE MODE; }
step sh1 { LOCK TABLE lt IN SHARE MODE; }
step r1 { SELECT max(a) FROM lt; }
step i1 { INSERT INTO lt SELECT max(a) + 1 FROM lt; }
step c1 { COMMIT; }

session s2
step b2 { BEGIN ISOLATION LEVEL READ COMMITTED; }
step sh2 { LOCK TABLE lt IN SHARE MODE; }
step w2 { INSERT INTO lt VALUES (10); }
step r2 { SELECT max(a) FROM lt; }
step u2 { INSERT INTO lu VALUES (2); }
step c2 { COMMIT; }

session s3
step b3 { BEGIN ISOLATION LEVEL READ COMMITTED; }
step l3 { LOCK TABLE lt IN EXCLUSIVE MODE; }
step sh3 { LOCK TABLE lt IN SHARE MODE; }
step r3 { SELECT max(a) FROM lt; }
step i3 { INSERT INTO lt SELECT max(a) + 1 FROM lt; }
step u3 { INSERT INTO lu VALUES (3); }
step c3 { COMMIT; }

session final
step final { SELECT 'lt' AS tbl, a::text AS v1 FROM lt UNION ALL SELECT 'lu', a::text FROM lu ORDER BY 1, 2; }

# A writer beside EXCLUSIVE, and the lock holder commits first.
permutation b1 b2 l1 w2 r1 i1 c1 c2 final

# The writer was there before the lock and commits between the lock and the read.
permutation b1 b2 w2 l1 c2 r1 i1 c1 final

# The same, but the lock holder only reads.
permutation b1 b2 w2 l1 c2 r1 c1 final

# The writer has committed before the lock.
permutation b1 b2 w2 c2 l1 r1 i1 c1 final

# Two EXCLUSIVE locks, each inserts one more than the largest value.
permutation b1 b3 l1 l3 r1 i1 c1 r3 i3 c3 final

# Two SHARE locks go together.
permutation b1 b2 sh1 sh2 r1 r2 u2 c1 c2 final

# A writer beside SHARE, and the lock holder commits first.
permutation b2 b3 sh3 w2 r3 u3 c3 c2 final

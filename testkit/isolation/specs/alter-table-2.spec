# Adapted from src/test/isolation/specs/alter-table-2.spec of PostgreSQL 18.6.
# ALTER TABLE - Add foreign keys with concurrent reads
#
# ADD CONSTRAINT uses ShareRowExclusiveLock so we mix writes with it
# to see what works or waits.

setup { CREATE TABLE a (i int PRIMARY KEY); CREATE TABLE b (a_id int); INSERT INTO a VALUES (0), (1), (2), (3); INSERT INTO b SELECT generate_series(1,1000) % 4; }
teardown { DROP TABLE a, b; }

session s1
step s1a { BEGIN ISOLATION LEVEL READ COMMITTED; }
step s1b { ALTER TABLE b ADD CONSTRAINT bfk FOREIGN KEY (a_id) REFERENCES a (i) NOT VALID; }
step s1c { COMMIT; }

session s2
step s2a { BEGIN ISOLATION LEVEL READ COMMITTED; }
step s2b { SELECT * FROM a WHERE i = 1 LIMIT 1 FOR UPDATE; }
step s2c { SELECT * FROM b WHERE a_id = 3 LIMIT 1 FOR UPDATE; }
step s2d { INSERT INTO b VALUES (0); }
step s2e { INSERT INTO a VALUES (4); }
step s2f { COMMIT; }

session final
step final { SELECT 'a' AS tbl, i::text AS v1, NULL::text AS v2 FROM a UNION ALL SELECT 'b', a_id::text, count(*)::text FROM b GROUP BY a_id ORDER BY 1, 2, 3; }

permutation s1a s1b s1c s2a s2b s2c s2d s2e s2f final
permutation s1a s1b s2a s1c s2b s2c s2d s2e s2f final
permutation s1a s1b s2a s2b s1c s2c s2d s2e s2f final
permutation s1a s1b s2a s2b s2c s1c s2d s2e s2f final
permutation s1a s1b s2a s2b s2c s2d s1c s2e s2f final
permutation s1a s2a s1b s1c s2b s2c s2d s2e s2f final
permutation s1a s2a s1b s2b s1c s2c s2d s2e s2f final
permutation s1a s2a s1b s2b s2c s1c s2d s2e s2f final
permutation s1a s2a s1b s2b s2c s2d s1c s2e s2f final
permutation s1a s2a s2b s1b s1c s2c s2d s2e s2f final
permutation s1a s2a s2b s1b s2c s1c s2d s2e s2f final
permutation s1a s2a s2b s1b s2c s2d s1c s2e s2f final
permutation s1a s2a s2b s2c s1b s1c s2d s2e s2f final
permutation s1a s2a s2b s2c s1b s2d s1c s2e s2f final
permutation s1a s2a s2b s2c s2d s1b s2e s2f s1c final
permutation s1a s2a s2b s2c s2d s2e s1b s2f s1c final
permutation s1a s2a s2b s2c s2d s2e s2f s1b s1c final
permutation s2a s1a s1b s1c s2b s2c s2d s2e s2f final
permutation s2a s1a s1b s2b s1c s2c s2d s2e s2f final
permutation s2a s1a s1b s2b s2c s1c s2d s2e s2f final
permutation s2a s1a s1b s2b s2c s2d s1c s2e s2f final
permutation s2a s1a s2b s1b s1c s2c s2d s2e s2f final
permutation s2a s1a s2b s1b s2c s1c s2d s2e s2f final
permutation s2a s1a s2b s1b s2c s2d s1c s2e s2f final
permutation s2a s1a s2b s2c s1b s1c s2d s2e s2f final
permutation s2a s1a s2b s2c s1b s2d s1c s2e s2f final
permutation s2a s1a s2b s2c s2d s1b s2e s2f s1c final
permutation s2a s1a s2b s2c s2d s2e s1b s2f s1c final
permutation s2a s1a s2b s2c s2d s2e s2f s1b s1c final
permutation s2a s2b s1a s1b s1c s2c s2d s2e s2f final
permutation s2a s2b s1a s1b s2c s1c s2d s2e s2f final
permutation s2a s2b s1a s1b s2c s2d s1c s2e s2f final
permutation s2a s2b s1a s2c s1b s1c s2d s2e s2f final
permutation s2a s2b s1a s2c s1b s2d s1c s2e s2f final
permutation s2a s2b s1a s2c s2d s1b s2e s2f s1c final
permutation s2a s2b s1a s2c s2d s2e s1b s2f s1c final
permutation s2a s2b s1a s2c s2d s2e s2f s1b s1c final
permutation s2a s2b s2c s1a s1b s1c s2d s2e s2f final
permutation s2a s2b s2c s1a s1b s2d s1c s2e s2f final
permutation s2a s2b s2c s1a s2d s1b s2e s2f s1c final
permutation s2a s2b s2c s1a s2d s2e s1b s2f s1c final
permutation s2a s2b s2c s1a s2d s2e s2f s1b s1c final
permutation s2a s2b s2c s2d s1a s1b s2e s2f s1c final
permutation s2a s2b s2c s2d s1a s2e s1b s2f s1c final
permutation s2a s2b s2c s2d s1a s2e s2f s1b s1c final
permutation s2a s2b s2c s2d s2e s1a s1b s2f s1c final
permutation s2a s2b s2c s2d s2e s1a s2f s1b s1c final
permutation s2a s2b s2c s2d s2e s2f s1a s1b s1c final

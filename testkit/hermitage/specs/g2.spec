# Anti-Dependency Cycles (G2): write skew on a search, where each transaction inserts a row the other one looked for.

setup { CREATE TABLE test (id int PRIMARY KEY, value int); INSERT INTO test (id, value) VALUES (1, 10), (2, 20); }
teardown { DROP TABLE test; }

session t1
step t1_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t1_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t1_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t1_read_multiples_of_3 { SELECT * FROM test WHERE value % 3 = 0 ORDER BY id; }
step t1_insert { INSERT INTO test (id, value) VALUES (3, 30); }
step t1_commit { COMMIT; }

session t2
step t2_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t2_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t2_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t2_read_multiples_of_3 { SELECT * FROM test WHERE value % 3 = 0 ORDER BY id; }
step t2_insert { INSERT INTO test (id, value) VALUES (4, 42); }
step t2_commit { COMMIT; }

session final
step final { SELECT * FROM test ORDER BY id; }

permutation t1_rc t2_rc t1_read_multiples_of_3 t2_read_multiples_of_3 t1_insert t2_insert t1_commit t2_commit final
permutation t1_rr t2_rr t1_read_multiples_of_3 t2_read_multiples_of_3 t1_insert t2_insert t1_commit t2_commit final
permutation t1_s t2_s t1_read_multiples_of_3 t2_read_multiples_of_3 t1_insert t2_insert t1_commit t2_commit final

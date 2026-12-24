# Read Skew (G-single): a transaction must not see one row before and another row after somebody's commit.

setup { CREATE TABLE test (id int PRIMARY KEY, value int); INSERT INTO test (id, value) VALUES (1, 10), (2, 20); }
teardown { DROP TABLE test; }

session t1
step t1_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t1_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t1_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t1_read_1 { SELECT * FROM test WHERE id = 1; }
step t1_read_2 { SELECT * FROM test WHERE id = 2; }
step t1_commit { COMMIT; }

session t2
step t2_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t2_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t2_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t2_read_1 { SELECT * FROM test WHERE id = 1; }
step t2_read_2 { SELECT * FROM test WHERE id = 2; }
step t2_update_1 { UPDATE test SET value = 12 WHERE id = 1; }
step t2_update_2 { UPDATE test SET value = 18 WHERE id = 2; }
step t2_commit { COMMIT; }

session final
step final { SELECT * FROM test ORDER BY id; }

permutation t1_rc t2_rc t1_read_1 t2_read_1 t2_read_2 t2_update_1 t2_update_2 t2_commit t1_read_2 t1_commit final
permutation t1_rr t2_rr t1_read_1 t2_read_1 t2_read_2 t2_update_1 t2_update_2 t2_commit t1_read_2 t1_commit final
permutation t1_s t2_s t1_read_1 t2_read_1 t2_read_2 t2_update_1 t2_update_2 t2_commit t1_read_2 t1_commit final

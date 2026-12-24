# Observed Transaction Vanishes (OTV): who has seen one write of a transaction must see all its writes.

setup { CREATE TABLE test (id int PRIMARY KEY, value int); INSERT INTO test (id, value) VALUES (1, 10), (2, 20); }
teardown { DROP TABLE test; }

session t1
step t1_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t1_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t1_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t1_update_1 { UPDATE test SET value = 11 WHERE id = 1; }
step t1_update_2 { UPDATE test SET value = 19 WHERE id = 2; }
step t1_commit { COMMIT; }

session t2
step t2_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t2_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t2_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t2_update_1 { UPDATE test SET value = 12 WHERE id = 1; }
step t2_update_2 { UPDATE test SET value = 18 WHERE id = 2; }
step t2_commit { COMMIT; }

session t3
step t3_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t3_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t3_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t3_read_1 { SELECT * FROM test WHERE id = 1; }
step t3_read_2 { SELECT * FROM test WHERE id = 2; }
step t3_read_2_again { SELECT * FROM test WHERE id = 2; }
step t3_read_1_again { SELECT * FROM test WHERE id = 1; }
step t3_commit { COMMIT; }

session final
step final { SELECT * FROM test ORDER BY id; }

permutation t1_rc t2_rc t3_rc t1_update_1 t1_update_2 t2_update_1 t1_commit t3_read_1 t2_update_2 t3_read_2 t2_commit t3_read_2_again t3_read_1_again t3_commit final
permutation t1_rr t2_rr t3_rr t1_update_1 t1_update_2 t2_update_1 t1_commit t3_read_1 t2_update_2 t3_read_2 t2_commit t3_read_2_again t3_read_1_again t3_commit final
permutation t1_s t2_s t3_s t1_update_1 t1_update_2 t2_update_1 t1_commit t3_read_1 t2_update_2 t3_read_2 t2_commit t3_read_2_again t3_read_1_again t3_commit final

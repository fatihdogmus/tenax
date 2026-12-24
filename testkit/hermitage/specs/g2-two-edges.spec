# Anti-Dependency Cycles (G2), the example of Fekete et al.: a reader makes two other transactions impossible to order.

setup { CREATE TABLE test (id int PRIMARY KEY, value int); INSERT INTO test (id, value) VALUES (1, 10), (2, 20); }
teardown { DROP TABLE test; }

session t1
step t1_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t1_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t1_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t1_read { SELECT * FROM test ORDER BY id; }
step t1_update_1 { UPDATE test SET value = 0 WHERE id = 1; }
step t1_commit { COMMIT; }

session t2
step t2_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t2_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t2_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t2_update_2 { UPDATE test SET value = value + 5 WHERE id = 2; }
step t2_commit { COMMIT; }

session t3
step t3_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t3_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t3_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t3_read { SELECT * FROM test ORDER BY id; }
step t3_commit { COMMIT; }

session final
step final { SELECT * FROM test ORDER BY id; }

permutation t1_rc t1_read t2_rc t2_update_2 t2_commit t3_rc t3_read t3_commit t1_update_1 t1_commit final
permutation t1_rr t1_read t2_rr t2_update_2 t2_commit t3_rr t3_read t3_commit t1_update_1 t1_commit final
permutation t1_s t1_read t2_s t2_update_2 t2_commit t3_s t3_read t3_commit t1_update_1 t1_commit final

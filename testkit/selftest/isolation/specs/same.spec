setup { CREATE TABLE test (id int PRIMARY KEY, value int); INSERT INTO test (id, value) VALUES (1, 10), (2, 20); }
teardown { DROP TABLE test; }

session t1
step t1_begin { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t1_update { UPDATE test SET value = 11 WHERE id = 1; }
step t1_commit { COMMIT; }

session t2
step t2_begin { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t2_read { SELECT * FROM test ORDER BY id; }
step t2_commit { COMMIT; }

session final
step final { SELECT * FROM test ORDER BY id; }

permutation t1_begin t2_begin t1_update t2_read t1_commit t2_commit final
permutation t1_begin t1_update t1_commit t2_begin t2_read t2_commit final

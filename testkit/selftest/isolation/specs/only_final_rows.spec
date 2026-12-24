# Nobody reads anything. Only the final rows do not fit a serial order.

setup { CREATE TABLE test (id int PRIMARY KEY, value int); INSERT INTO test (id, value) VALUES (1, 10), (2, 20); }
teardown { DROP TABLE test; }

session t1
step t1_begin { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t1_update { UPDATE test SET value = (SELECT sum(value) FROM test) WHERE id = 1; }
step t1_commit { COMMIT; }

session t2
step t2_begin { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t2_update { UPDATE test SET value = (SELECT sum(value) FROM test) WHERE id = 2; }
step t2_commit { COMMIT; }

session final
step final { SELECT * FROM test ORDER BY id; }

permutation t1_begin t2_begin t1_update t2_update t1_commit t2_commit final

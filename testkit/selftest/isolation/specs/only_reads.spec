# The final rows fit a serial order. What t1 reads does not.

setup { CREATE TABLE test (id int PRIMARY KEY, value int); INSERT INTO test (id, value) VALUES (1, 10), (2, 20); }
teardown { DROP TABLE test; }

session t1
step t1_begin { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t1_read { SELECT * FROM test ORDER BY id; }
step t1_read_again { SELECT * FROM test ORDER BY id; }
step t1_commit { COMMIT; }

session t2
step t2_begin { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t2_update { UPDATE test SET value = 11 WHERE id = 1; }
step t2_commit { COMMIT; }

session final
step final { SELECT * FROM test ORDER BY id; }

permutation t1_begin t2_begin t1_read t2_update t2_commit t1_read_again t1_commit final

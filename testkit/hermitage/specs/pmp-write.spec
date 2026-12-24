# Predicate-Many-Preceders (PMP), write predicates: a DELETE must find the rows that its transaction sees.

setup { CREATE TABLE test (id int PRIMARY KEY, value int); INSERT INTO test (id, value) VALUES (1, 10), (2, 20); }
teardown { DROP TABLE test; }

session t1
step t1_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t1_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t1_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t1_update_all { UPDATE test SET value = value + 10; }
step t1_commit { COMMIT; }

session t2
step t2_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step t2_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step t2_s { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t2_delete_20 { DELETE FROM test WHERE value = 20; }
step t2_read_20 { SELECT * FROM test WHERE value = 20 ORDER BY id; }
step t2_commit { COMMIT; }

session final
step final { SELECT * FROM test ORDER BY id; }

permutation t1_rc t2_rc t1_update_all t2_delete_20 t1_commit t2_read_20 t2_commit final
permutation t1_rr t2_rr t1_update_all t2_delete_20 t1_commit t2_read_20 t2_commit final
permutation t1_s t2_s t1_update_all t2_delete_20 t1_commit t2_read_20 t2_commit final

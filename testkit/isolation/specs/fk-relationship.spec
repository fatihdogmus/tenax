# Adapted from src/postgres/src/test/isolation/specs/yb.orig.fk-relationship.spec of YugabyteDB 4a76dd6331da1e5fc2bcb563e4aefc50b549833d.
# Copyright (c) YugabyteDB, Inc., licensed under the Apache License, Version 2.0 (see LICENSE).
# Two transactions update the two columns of one foreign key together.

setup { CREATE TABLE ref_tb(k1 INT, k2 INT, PRIMARY KEY(k1, k2)); CREATE TABLE tb(k INT PRIMARY KEY, fk1 INT, fk2 INT, FOREIGN KEY(fk1, fk2) REFERENCES ref_tb(k1, k2)); INSERT INTO ref_tb VALUES(1, 1), (10, 1), (1, 10); INSERT INTO tb VALUES(1, 1, 1); }
teardown { DROP TABLE ref_tb CASCADE; DROP TABLE tb; }

session s1
step s1_serializable_txn { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step s1_repeatable_read_txn { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step s1_read_committed_txn { BEGIN ISOLATION LEVEL READ COMMITTED; }
step s1_update_fk1 { UPDATE tb SET fk1 = 10 WHERE k = 1; }
step s1_commit { COMMIT; }

session s2
step s2_serializable_txn { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step s2_repeatable_read_txn { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step s2_read_committed_txn { BEGIN ISOLATION LEVEL READ COMMITTED; }
step s2_update_fk2 { UPDATE tb SET fk2 = 10 WHERE k = 1; }
step s2_commit { COMMIT; }

session final
step final { SELECT 'tb' AS tbl, k::text AS v1, fk1::text AS v2, fk2::text AS v3 FROM tb UNION ALL SELECT 'ref_tb', k1::text, k2::text, NULL::text FROM ref_tb ORDER BY 1, 2, 3, 4; }

# Transactions
permutation s1_serializable_txn s2_serializable_txn s1_update_fk1 s2_update_fk2 s1_commit s2_commit final
permutation s1_repeatable_read_txn s2_repeatable_read_txn s1_update_fk1 s2_update_fk2 s1_commit s2_commit final
permutation s1_read_committed_txn s2_read_committed_txn s1_update_fk1 s2_update_fk2 s1_commit s2_commit final

# Fastpath
permutation s1_serializable_txn s1_update_fk1 s2_update_fk2 s1_commit final
permutation s1_read_committed_txn s1_update_fk1 s2_update_fk2 s1_commit final
permutation s1_repeatable_read_txn s1_update_fk1 s2_update_fk2 s1_commit final

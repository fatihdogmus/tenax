# Adapted from src/postgres/src/test/isolation/specs/yb.orig.fk_triggers_use_latest_snapshot.spec of YugabyteDB 4a76dd6331da1e5fc2bcb563e4aefc50b549833d.
# Copyright (c) YugabyteDB, Inc., licensed under the Apache License, Version 2.0 (see LICENSE).
# A foreign key has the following set of triggers:
#
#     RI_FKey_noaction_del
#     RI_FKey_restrict_del
#     RI_FKey_noaction_upd
#     RI_FKey_restrict_upd
#     RI_FKey_cascade_del
#     RI_FKey_cascade_upd
#     RI_FKey_setnull_del
#     RI_FKey_setnull_upd
#     RI_FKey_setdefault_del
#     RI_FKey_setdefault_upd
#     RI_FKey_check_ins
#     RI_FKey_check_upd
#
# These triggers (except the last 2) operate on the latest snapshot instead of the transaction
# snapshot. If they operated on the transaction snapshot, it would result in fk violations going
# undetected.

setup { DROP TABLE IF EXISTS pk_rel, fk_rel; CREATE TABLE pk_rel (h INT PRIMARY KEY, v_no_action VARCHAR UNIQUE, v_restrict VARCHAR UNIQUE, v_cascade VARCHAR UNIQUE); CREATE TABLE fk_rel (h INT PRIMARY KEY, v_no_action VARCHAR REFERENCES pk_rel(v_no_action) DEFERRABLE, v_restrict VARCHAR REFERENCES pk_rel(v_restrict) ON DELETE RESTRICT ON UPDATE RESTRICT DEFERRABLE, v_cascade VARCHAR REFERENCES pk_rel(v_cascade) ON DELETE CASCADE ON UPDATE CASCADE DEFERRABLE); INSERT INTO pk_rel VALUES (1, 'g', NULL, NULL); INSERT INTO pk_rel VALUES (2, NULL, 'g', NULL); INSERT INTO pk_rel VALUES (3, NULL, NULL, 'g'); }
teardown { DROP TABLE fk_rel, pk_rel; }

session s1
step s1_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step s1_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step s1_sr { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step s1_commit { COMMIT; }
step s1_ins { INSERT INTO fk_rel VALUES (1, 'g', 'g', 'g'); }

session s2
step s2_rc { BEGIN ISOLATION LEVEL READ COMMITTED; }
step s2_rr { BEGIN ISOLATION LEVEL REPEATABLE READ; }
step s2_sr { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step s2_set_deferred { SET CONSTRAINTS ALL DEFERRED; }
step s2_commit { COMMIT; }

step s2_del_no_action_col { DELETE FROM pk_rel WHERE v_no_action='g'; }
step s2_ins_no_action_col { INSERT INTO pk_rel VALUES (5000, 'g'); }
step s2_upd_no_action_col { UPDATE pk_rel SET v_no_action='a' WHERE v_no_action='g'; }

step s2_del_restrict_col { DELETE FROM pk_rel WHERE v_restrict='g'; }
step s2_upd_restrict_col { UPDATE pk_rel SET v_restrict='a' WHERE v_restrict='g'; }

step s2_del_cascade_col { DELETE FROM pk_rel WHERE v_cascade='g'; }
step s2_upd_cascade_col { UPDATE pk_rel SET v_cascade='a' WHERE v_cascade='g'; }

step s2_read_pk_rel { SELECT * FROM pk_rel ORDER BY h; }

session final
step final { SELECT 'fk_rel' AS tbl, h::text AS v1, v_no_action::text AS v2, v_restrict::text AS v3, v_cascade::text AS v4 FROM fk_rel UNION ALL SELECT 'pk_rel', h::text, v_no_action::text, v_restrict::text, v_cascade::text FROM pk_rel ORDER BY 1, 2, 3, 4, 5; }

# DELETE NO ACTION
# Transaction block INSERT and transaction block DELETE/UPDATE
permutation s1_rc s2_rc s1_ins s2_del_no_action_col s1_commit s2_commit final
permutation s1_rr s2_rr s1_ins s2_del_no_action_col s1_commit s2_commit final
permutation s1_sr s2_sr s1_ins s2_del_no_action_col s1_commit s2_commit final
# Fast path INSERT
permutation s2_rc s1_ins s2_del_no_action_col s2_commit final
permutation s2_rr s1_ins s2_del_no_action_col s2_commit final
permutation s2_rr s2_read_pk_rel s1_ins s2_del_no_action_col s2_commit final
permutation s2_sr s1_ins s2_del_no_action_col s2_commit final
# Fast path DELETE/UPDATE
permutation s1_rc s1_ins s2_del_no_action_col s1_commit final

# DELETE NO ACTION with deferrable trigger, another pk row has been added to satisfy fk
# Transaction block INSERT and transaction block DELETE/UPDATE
permutation s1_rc s2_rc s2_set_deferred s1_ins s2_del_no_action_col s1_commit s2_ins_no_action_col s2_commit final
permutation s1_rr s2_rr s2_set_deferred s1_ins s2_del_no_action_col s1_commit s2_ins_no_action_col s2_commit final
permutation s1_sr s2_sr s2_set_deferred s1_ins s2_del_no_action_col s1_commit s2_ins_no_action_col s2_commit final
# Fast path INSERT
permutation s2_rc s2_set_deferred s1_ins s2_del_no_action_col s2_ins_no_action_col s2_commit final
permutation s2_rr s2_set_deferred s1_ins s2_del_no_action_col s2_ins_no_action_col s2_commit final
permutation s2_rr s2_set_deferred s2_read_pk_rel s1_ins s2_del_no_action_col s2_ins_no_action_col s2_commit final
permutation s2_sr s2_set_deferred s1_ins s2_del_no_action_col s2_ins_no_action_col s2_commit final

# UPDATE NO ACTION
# Transaction block INSERT and transaction block DELETE/UPDATE
permutation s1_rc s2_rc s1_ins s2_upd_no_action_col s1_commit s2_commit final
permutation s1_rr s2_rr s1_ins s2_upd_no_action_col s1_commit s2_commit final
permutation s1_sr s2_sr s1_ins s2_upd_no_action_col s1_commit s2_commit final
# Fast path INSERT
permutation s2_rc s1_ins s2_upd_no_action_col s2_commit final
permutation s2_rr s1_ins s2_upd_no_action_col s2_commit final
permutation s2_rr s2_read_pk_rel s1_ins s2_upd_no_action_col s2_commit final
permutation s2_sr s1_ins s2_upd_no_action_col s2_commit final
# Fast path DELETE/UPDATE
permutation s1_rc s1_ins s2_upd_no_action_col s1_commit final

# UPDATE NO ACTION with deferrable trigger, another pk row has been added to satisfy fk
# Transaction block INSERT and transaction block DELETE/UPDATE
permutation s1_rc s2_rc s2_set_deferred s1_ins s2_upd_no_action_col s1_commit s2_ins_no_action_col s2_commit final
permutation s1_rr s2_rr s2_set_deferred s1_ins s2_upd_no_action_col s1_commit s2_ins_no_action_col s2_commit final
permutation s1_sr s2_sr s2_set_deferred s1_ins s2_upd_no_action_col s1_commit s2_ins_no_action_col s2_commit final
# Fast path INSERT
permutation s2_rc s2_set_deferred s1_ins s2_upd_no_action_col s2_ins_no_action_col s2_commit final
permutation s2_rr s2_set_deferred s1_ins s2_upd_no_action_col s2_ins_no_action_col s2_commit final
permutation s2_rr s2_set_deferred s2_read_pk_rel s1_ins s2_upd_no_action_col s2_ins_no_action_col s2_commit final
permutation s2_sr s2_set_deferred s1_ins s2_upd_no_action_col s2_ins_no_action_col s2_commit final

# DELETE RESTRICT
permutation s1_rr s2_rr s2_read_pk_rel s1_ins s2_del_restrict_col s1_commit s2_commit final
permutation s1_rr s2_rr s2_set_deferred s2_read_pk_rel s1_ins s2_del_restrict_col s1_commit s2_commit final

# UPDATE RESTRICT
permutation s1_rr s2_rr s2_read_pk_rel s1_ins s2_upd_restrict_col s1_commit s2_commit final
permutation s1_rr s2_rr s2_set_deferred s2_read_pk_rel s1_ins s2_upd_restrict_col s1_commit s2_commit final

# DELETE CASCADE
permutation s1_rr s2_rr s2_read_pk_rel s1_ins s2_del_cascade_col s1_commit s2_commit final

# UPDATE CASCADE
permutation s1_rr s2_rr s2_read_pk_rel s1_ins s2_upd_cascade_col s1_commit s2_commit final

# Miscellaneous:
# (1) DELETE on pk_rel blocks an insert on fk_rel.
permutation s1_rc s2_rc s2_del_no_action_col s1_ins s2_commit s1_commit final

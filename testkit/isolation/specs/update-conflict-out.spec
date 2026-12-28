# Adapted from src/test/isolation/specs/update-conflict-out.spec of PostgreSQL 18.6.
# Test for interactions between SSI's "conflict out" handling for heapam and
# concurrently updated tuple
#
# See bug report:
# https://postgr.es/m/db7b729d-0226-d162-a126-8a8ab2dc4443%40jepsen.io

setup { CREATE TABLE txn0(id int4 PRIMARY KEY, val TEXT); CREATE TABLE txn1(id int4 PRIMARY KEY, val TEXT); }
teardown { DROP TABLE txn0; DROP TABLE txn1; }

session foo
step b_foo { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step foo_select { SELECT * FROM txn0 WHERE id = 42; }
step foo_insert { INSERT INTO txn1 SELECT 7, 'foo_insert'; }
step foo_commit { COMMIT; }

session bar
step b_bar { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step bar_select { SELECT * FROM txn1 WHERE id = 7; }
step bar_insert { INSERT INTO txn0 SELECT 42, 'bar_insert'; }
step bar_commit { COMMIT; }

# This session creates the conditions that confused bar's "conflict out"
# handling in old releases affected by bug:
session trouble
step b_trouble { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step trouble_update { UPDATE txn1 SET val = 'add physical version for "bar_select"' WHERE id = 7; }
step trouble_delete { DELETE FROM txn1 WHERE id = 7; }
step trouble_abort { ROLLBACK; }

session final
step final { SELECT 'txn0' AS tbl, id::text AS v1, val::text AS v2 FROM txn0 UNION ALL SELECT 'txn1', id::text, val::text FROM txn1 ORDER BY 1, 2, 3; }

# Updates tuple...
# Should observe one distinct XID per version
# "bar" should fail here at the latest
permutation b_foo b_bar b_trouble foo_select bar_insert foo_insert foo_commit trouble_update bar_select bar_commit trouble_abort final

# Same as above, but "trouble" session DELETEs this time around
# Deletes tuple...
# Should observe foo's XID
# "bar" should fail here at the latest
permutation b_foo b_bar b_trouble foo_select bar_insert foo_insert foo_commit trouble_delete bar_select bar_commit trouble_abort final

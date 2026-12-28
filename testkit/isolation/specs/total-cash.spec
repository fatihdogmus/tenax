# Adapted from src/test/isolation/specs/total-cash.spec of PostgreSQL 18.6.
# Total Cash test
#
# Another famous test of snapshot isolation anomaly.
#
# Any overlap between the transactions must cause a serialization failure.

setup { CREATE TABLE accounts (accountid text NOT NULL PRIMARY KEY, balance numeric not null); INSERT INTO accounts VALUES ('checking', 600),('savings',600); }
teardown { DROP TABLE accounts; }

session s1
step b1 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step wx1 { UPDATE accounts SET balance = balance - 200 WHERE accountid = 'checking'; }
step rxy1 { SELECT SUM(balance) FROM accounts; }
step c1 { COMMIT; }

session s2
step b2 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step wy2 { UPDATE accounts SET balance = balance - 200 WHERE accountid = 'savings'; }
step rxy2 { SELECT SUM(balance) FROM accounts; }
step c2 { COMMIT; }

session final
step final { SELECT * FROM accounts ORDER BY accountid, balance; }

permutation b1 b2 wx1 rxy1 c1 wy2 rxy2 c2 final
permutation b1 b2 wx1 rxy1 wy2 c1 rxy2 c2 final
permutation b1 b2 wx1 rxy1 wy2 rxy2 c1 c2 final
permutation b1 b2 wx1 rxy1 wy2 rxy2 c2 c1 final
permutation b1 b2 wx1 wy2 rxy1 c1 rxy2 c2 final
permutation b1 b2 wx1 wy2 rxy1 rxy2 c1 c2 final
permutation b1 b2 wx1 wy2 rxy1 rxy2 c2 c1 final
permutation b1 b2 wx1 wy2 rxy2 rxy1 c1 c2 final
permutation b1 b2 wx1 wy2 rxy2 rxy1 c2 c1 final
permutation b1 b2 wx1 wy2 rxy2 c2 rxy1 c1 final
permutation b1 b2 wy2 wx1 rxy1 c1 rxy2 c2 final
permutation b1 b2 wy2 wx1 rxy1 rxy2 c1 c2 final
permutation b1 b2 wy2 wx1 rxy1 rxy2 c2 c1 final
permutation b1 b2 wy2 wx1 rxy2 rxy1 c1 c2 final
permutation b1 b2 wy2 wx1 rxy2 rxy1 c2 c1 final
permutation b1 b2 wy2 wx1 rxy2 c2 rxy1 c1 final
permutation b1 b2 wy2 rxy2 wx1 rxy1 c1 c2 final
permutation b1 b2 wy2 rxy2 wx1 rxy1 c2 c1 final
permutation b1 b2 wy2 rxy2 wx1 c2 rxy1 c1 final
permutation b1 b2 wy2 rxy2 c2 wx1 rxy1 c1 final

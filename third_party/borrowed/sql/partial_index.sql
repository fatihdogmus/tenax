-- From https://github.com/cockroachdb/cockroach/blob/v23.2.15/pkg/sql/logictest/testdata/logic_test/partial_index
-- Modified by the Tenax authors: only statements that PostgreSQL has, in PostgreSQL's syntax.
-- The Business Source License of the original (see COCKROACH-BSL.txt) changed to the Apache License 2.0 on 2026-10-01.

-- Partial Indexes

CREATE TABLE t1 (a INT);
CREATE INDEX ON t1 (a) WHERE a = 0;

CREATE TABLE t2 (a INT);
CREATE INDEX ON t2 (a) WHERE false;

DROP TABLE t2;

-- Allow immutable functions.
CREATE TABLE t3 (a INT);
CREATE INDEX ON t3 (a) WHERE abs(1) > 2;

DROP TABLE t3;

-- Don't allow non-boolean expressions.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE 1;
DROP TABLE error;

-- Don't allow columns not in table.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE b = 3;
DROP TABLE error;

-- Don't allow non-immutable operators.
CREATE TABLE error (t TIMESTAMPTZ);
CREATE INDEX ON error (t) WHERE t < now();
DROP TABLE error;

CREATE TABLE error (t TIMESTAMPTZ);
CREATE INDEX ON error (t) WHERE t::TEXT = 'foo';
DROP TABLE error;

CREATE TABLE error (t TIMESTAMPTZ, i TIMESTAMP);
CREATE INDEX ON error (t) WHERE i = t;
DROP TABLE error;

CREATE TABLE error (t FLOAT);
CREATE INDEX ON error (t) WHERE t < random();
DROP TABLE error;

-- Don't allow variable subexpressions.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE count(*) = 1;
DROP TABLE error;

-- Don't allow subqueries.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE (SELECT true);
DROP TABLE error;

-- Don't allow aggregate functions.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE sum(a) > 1;
DROP TABLE error;

-- Don't allow window functions.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE row_number() OVER () > 1;
DROP TABLE error;

-- Don't allow set-returning functions.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE generate_series(1, 1);
DROP TABLE error;

-- Fail on bad types.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE false - true;
DROP TABLE error;

-- Don't allow references to other tables.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE t1.a > 0;
DROP TABLE error;

DROP TABLE t1;

-- Don't allow references to unknown tables.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE unknown.a > 0;
DROP TABLE error;

-- Don't allow reference to unknown databases.
CREATE TABLE error (a INT);
CREATE INDEX ON error (a) WHERE unknown.error.a > 9;
DROP TABLE error;

-- Validate CREATE TABLE ... UNIQUE INDEX predicate.

CREATE TABLE t4 (a INT);
CREATE UNIQUE INDEX ON t4 (a) WHERE a = 0;

CREATE TABLE error (a INT);
CREATE UNIQUE INDEX ON error (a) WHERE 1;
DROP TABLE error;

-- Validate CREATE INDEX predicate.

CREATE TABLE t5 (a INT);

CREATE INDEX t5i ON t5 (a) WHERE a = 0;

-- Don't allow invalid predicates.
CREATE INDEX error ON t5 (a) WHERE 1;

-- Don't allow references to other tables in predicates.
CREATE INDEX error ON t5 (a) WHERE t4.a = 1;

DROP TABLE t4;
DROP TABLE t5;

-- Dequalify table references.

CREATE TABLE t6 (a INT);
CREATE INDEX ON t6 (a) WHERE a > 0;
CREATE INDEX ON t6 (a) WHERE t6.a > 1;
CREATE INDEX ON t6 (a DESC) WHERE t6.a > 2;
CREATE UNIQUE INDEX ON t6 (a) WHERE a > 3;
CREATE UNIQUE INDEX ON t6 (a) WHERE t6.a > 4;
CREATE UNIQUE INDEX ON t6 (a DESC) WHERE t6.a > 5;

CREATE INDEX t6i1 ON t6 (a) WHERE a > 6;
CREATE INDEX t6i2 ON t6 (a) WHERE t6.a > 7;
CREATE INDEX t6i3 ON t6 (a DESC) WHERE t6.a > 8;

-- Renaming a column updates the index predicates.

ALTER TABLE t6 RENAME COLUMN a TO b;

-- Renaming a table keeps the index predicates intact.

ALTER TABLE t6 RENAME TO t7;

DROP TABLE t7;

-- Dropping a column referenced in the predicate drops the index.

CREATE TABLE t8 (
    a INT,
    b INT,
    c TEXT
);
CREATE INDEX ON t8 (a) WHERE b > 0;
CREATE INDEX ON t8 (a) WHERE c = 'foo';

ALTER TABLE t8 DROP COLUMN c;

DROP TABLE t8;

CREATE TABLE t9 (a INT, b INT);
CREATE INDEX ON t9 (a) WHERE b > 1;

DROP TABLE t9;

CREATE TABLE t11 (a INT, b INT);
CREATE UNIQUE INDEX ON t11 (a) WHERE b > 0;

CREATE UNIQUE INDEX t11_b_key ON t11 (b) WHERE a > 0;

DROP TABLE t11;

-- Update a non-indexed column referenced by the predicate.

CREATE TABLE a (
    a INT,
    b INT,
    c INT
);
CREATE INDEX idx_c_b_gt_1 ON a (c) WHERE b > 1;

INSERT INTO a VALUES (1, 1, 1);

UPDATE a SET b = b + 1 WHERE a = 1;

SELECT * FROM a WHERE b > 1;

DROP TABLE a;

-- Return error if evaluating the predicate errs and do not insert or update the
-- row.

CREATE TABLE b (a INT, b INT);
CREATE INDEX ON b (a) WHERE 1 / b = 1;

INSERT INTO b VALUES (1, 0);

SELECT count(1) FROM b;

INSERT INTO b VALUES (1, 1);

UPDATE b SET b = 0 WHERE a = 1;

SELECT * FROM b;

DROP TABLE b;

-- Update two rows where one is in a partial index and one is not.

CREATE TABLE c (
    k INT PRIMARY KEY,
    i INT
);
CREATE INDEX i_0_100_idx ON c (i) WHERE i > 0 AND i < 100;

INSERT INTO c VALUES (3, 30), (300, 3000);

UPDATE c SET i = i + 1;

SELECT * FROM c WHERE i > 0 AND i < 100;

DROP TABLE c;

-- Partial index entries are kept consistent throughout multiple mutations.

CREATE TABLE d (
    k INT PRIMARY KEY,
    i INT,
    f FLOAT,
    s TEXT,
    b BOOL
);
CREATE INDEX i_0_100_idx ON d (i) WHERE i > 0 and i < 100;
CREATE INDEX f_b_s_foo_idx ON d (f) WHERE b AND s = 'foo';

-- Inserting values populates partial indexes.

INSERT INTO d VALUES
    (1, 1, 1.0, 'foo', true),
    (2, 2, 2.0, 'foo', false),
    (3, 3, 3.0, 'bar', true),
    (100, 100, 100.0, 'foo', true),
    (200, 200, 200.0, 'foo', false),
    (300, 300, 300.0, 'bar', true);

SELECT * FROM d WHERE i > 0 AND i < 100 ORDER BY k;

SELECT * FROM d WHERE b AND s = 'foo' ORDER BY k;

-- Updating rows both in an out of partial index without changing partial index
-- eligibility.

UPDATE d SET i = i + 10;

SELECT * FROM d WHERE i > 0 AND i < 100 ORDER BY k;

-- Updating rows both in an out of partial index updates partial index entries
-- and changing eligibility.

UPDATE d SET s = 'foo';

SELECT * FROM d WHERE b AND s = 'foo' ORDER BY k;

-- Upsert a conflicting row, taking it out of the second partial index.

INSERT INTO d VALUES (300, 320, 300.0, 'bar', true) ON CONFLICT (k) DO UPDATE SET i = excluded.i, f = excluded.f, s = excluded.s, b = excluded.b;

SELECT * FROM d WHERE b AND s = 'foo' ORDER BY k;

-- Upsert a conflicting row, adding it into the second partial index.

INSERT INTO d VALUES (300, 330, 300.0, 'foo', true) ON CONFLICT (k) DO UPDATE SET i = excluded.i, f = excluded.f, s = excluded.s, b = excluded.b;

SELECT * FROM d WHERE b AND s = 'foo' ORDER BY k;

-- Upsert a non-conflicting row.

INSERT INTO d VALUES (400, 400, 400.0, 'foo', true) ON CONFLICT (k) DO UPDATE SET i = excluded.i, f = excluded.f, s = excluded.s, b = excluded.b;

SELECT * FROM d WHERE i > 0 AND i < 100 ORDER BY k;

SELECT * FROM d WHERE b AND s = 'foo' ORDER BY k;

-- Delete a row in both partial indexes.

DELETE FROM d WHERE k = 1;

SELECT * FROM d WHERE i > 0 AND i < 100 ORDER BY k;

SELECT * FROM d WHERE b AND s = 'foo' ORDER BY k;

-- Delete a row in one partial index.

DELETE FROM d WHERE k = 2;

SELECT * FROM d WHERE i > 0 AND i < 100 ORDER BY k;

SELECT * FROM d WHERE b AND s = 'foo' ORDER BY k;

-- Delete a row not in either partial index.

DELETE FROM d WHERE k = 200;

SELECT * FROM d WHERE i > 0 AND i < 100 ORDER BY k;

SELECT * FROM d WHERE b AND s = 'foo' ORDER BY k;

DROP TABLE d;

-- Backfill a partial index.

CREATE TABLE e (a INT, b INT);

INSERT INTO e VALUES
    (1, 10),
    (2, 20),
    (3, 30),
    (4, 40),
    (5, 50),
    (6, 60);

CREATE INDEX a_b_gt_30_idx ON e (a) WHERE b > 30;

-- Note: This is guaranteed to be a full scan over the partial index because b
-- is not an indexed column. Therefore, this is a valid way to retrieve all rows
-- that have entries in the partial index.
SELECT * FROM e WHERE b > 30 ORDER BY a;

DROP TABLE e;

-- Backfill a partial index when a new table is created in the same transaction.

BEGIN;

CREATE TABLE f (a INT, b INT);

INSERT INTO f VALUES (1, 10), (6, 60);

CREATE INDEX a_b_gt_30_idx ON f (a) WHERE b > 30;

COMMIT;

SELECT * FROM f WHERE b > 30;

DROP TABLE f;

-- Add a primary key to a table with a partial index.

CREATE TABLE j (k INT NOT NULL, a INT);
CREATE INDEX a_gt_5_idx ON j (a) WHERE a > 5;

INSERT INTO j VALUES (1, 1), (6, 6);

ALTER TABLE j ADD PRIMARY KEY (k);

SELECT * FROM j WHERE a > 5;

DROP TABLE j;

-- Backfill a unique partial index.

CREATE TABLE k (a INT, b INT);

INSERT INTO k VALUES (1, 1), (1, 2);

CREATE UNIQUE INDEX ON k (a) WHERE b > 0;

UPDATE k SET b = 0 WHERE b = 2;

CREATE UNIQUE INDEX ON k (a) WHERE b > 0;

SELECT * FROM k WHERE b > 0;

DROP TABLE k;

-- Truncate removes all entries from a partial index. The partial index is
-- preserved correctly in the new table.

CREATE TABLE l (
    a INT PRIMARY KEY,
    b INT
);
CREATE INDEX a_b_gt_5 ON l (a) WHERE b > 5;

INSERT INTO l VALUES (1, 1), (6, 6);

TRUNCATE l;

SELECT * FROM l WHERE b > 5;

INSERT INTO l VALUES (1, 1), (7, 7);

SELECT * FROM l WHERE b > 5;

DROP TABLE l;

-- Test unique partial indexes.

CREATE TABLE u (
    a INT,
    b INT
);
CREATE UNIQUE INDEX i ON u (a) WHERE b > 0;

-- Inserting multiple rows that conflicts fails.
INSERT INTO u VALUES (1, 1), (1, 2);

-- Inserting multiple rows that don't conflict succeeds.
INSERT INTO u VALUES (1, 1), (2, 2), (1, -1);

-- Inserting a row that conflicts with an existing row fails.
INSERT INTO u VALUES (1, 3);

SELECT * FROM u ORDER BY a, b;

-- Deleting and re-inserting a conflicting row is successful.
DELETE FROM u WHERE a = 2;
INSERT INTO u VALUES (2, 2);

-- Updating a row in the unique partial index to conflict with another row fails.
UPDATE u SET a = 2 WHERE b = 1;

-- Updating a row not in the unique partial index to conflict with a row in the
-- index fails.
UPDATE u SET a = 2, b = 1 WHERE b = -1;

-- Updating a row not in the unique index to remain out of the unique index
-- succeeds.
UPDATE u SET a = 2, b = -2 WHERE b = -1;

-- Updating a row in the unique index to a non-conflicting value in the unqiue
-- index succeeds.
UPDATE u SET a = 3, b = 3  WHERE b = 2;

SELECT * FROM u ORDER BY a, b;

DELETE FROM u;

-- Tests for ON CONFLICT DO NOTHING.

-- Inserting a row not contained in the unique index succeeds.
INSERT INTO u VALUES (1, -1) ON CONFLICT DO NOTHING;

SELECT * FROM u ORDER BY a, b;

-- Inserting a non-conflicting row succeeds.
INSERT INTO u VALUES (1, 1) ON CONFLICT DO NOTHING;

SELECT * FROM u ORDER BY a, b;

-- Inserting rows that aren't contained by the unique index succeeds.
INSERT INTO u VALUES (1, -10), (1, -100) ON CONFLICT DO NOTHING;
INSERT INTO u VALUES (1, -1000) ON CONFLICT DO NOTHING;

SELECT * FROM u ORDER BY a, b;

DELETE FROM u WHERE b IN (-10, -100, -1000);

-- Inserting multiple rows that conflict with each other inserts some of the
-- rows.
INSERT INTO u VALUES (2, 2), (2, 2), (2, -2) ON CONFLICT DO NOTHING;

SELECT * FROM u ORDER BY a, b;

-- Inserting a row that conflicts with an existing row is a no-op.
INSERT INTO u VALUES (1, 10) ON CONFLICT DO NOTHING;

SELECT * FROM u ORDER BY a, b;

-- Inserting one conflicting and one non-conflicting row inserts the
-- non-conflicting row.
INSERT INTO u VALUES (2, 20), (3, 3) ON CONFLICT DO NOTHING;

SELECT * FROM u ORDER BY a, b;

CREATE UNIQUE INDEX i2 ON u (b) WHERE a > 0;

-- Inserting a row that conflicts with a row via a second unique index is a
-- no-op.
INSERT INTO u VALUES (4, 3) ON CONFLICT DO NOTHING;

SELECT * FROM u ORDER BY a, b;

-- Inserting a row that conflicts with rows via two unique indexes is a no-op.
INSERT INTO u VALUES (1, 3) ON CONFLICT DO NOTHING;

SELECT * FROM u ORDER BY a, b;

-- Inserting rows that conflict with neither unique index succeeds.
INSERT INTO u VALUES (4, 4), (1, -10), (-10, 2) ON CONFLICT DO NOTHING;

SELECT * FROM u ORDER BY a, b;

DROP INDEX i2;

DELETE from u;

-- Tests for ON CONFLICT (a) [WHERE ...] DO NOTHING.

-- An ON CONFLICT without a WHERE clause cannot use a unique partial index as an
-- arbiter.
INSERT INTO u VALUES (1, 1) ON CONFLICT (a) DO NOTHING;

-- An ON CONFLICT with a WHERE clause cannot use a unique partial index if the
-- WHERE clause does not imply the partial index predicate.
INSERT INTO u VALUES (1, 1) ON CONFLICT (a) WHERE b < -1 DO NOTHING;

-- An ON CONFLICT without a WHERE clause can use a unique pseudo-partial index as
-- an arbiter.
CREATE UNIQUE INDEX i2 ON u (b) WHERE 1 = 1;

INSERT INTO u VALUES (1, 1) ON CONFLICT (b) DO NOTHING;

DELETE FROM u;

DROP INDEX i2;

-- An ON CONFLICT with any WHERE clause can use a unique non-partial index as an
-- arbiter.
CREATE UNIQUE INDEX i2 ON u (b);

INSERT INTO u VALUES (1, 1) ON CONFLICT (b) WHERE b > 0 DO NOTHING;

DROP INDEX i2;

-- An ON CONFLICT with a WHERE clause can be use a unique partial index if the
-- WHERE clause implies the partial index predicate.
INSERT INTO u VALUES (1, 1) ON CONFLICT (a) WHERE b > 1 DO NOTHING;
INSERT INTO u VALUES (1, 2) ON CONFLICT (a) WHERE b > 1 DO NOTHING;

SELECT * FROM u ORDER BY a, b;

-- There can be duplicate key errors from unique partial indexes that are not
-- arbiters.
CREATE UNIQUE INDEX i2 ON u (a) WHERE b < 0;

INSERT INTO u VALUES (-1, -1);

INSERT INTO u VALUES (-1, -1) ON CONFLICT (a) WHERE b > 0 DO NOTHING;

-- Two arbiters can be used to detect conflicts and avoid duplicate key errors.
INSERT INTO u VALUES (1, 2), (-1, -2) ON CONFLICT (a) WHERE b > 0 AND b < 0 DO NOTHING;

-- It is not valid to use non-immutable functions in an arbiter predicate with a
-- partial index as the arbiter index.
INSERT INTO u VALUES (1, 2)
ON CONFLICT (a) WHERE b < (CASE WHEN now() > '1980-01-01' THEN 0 ELSE 100 END) DO NOTHING;

DROP INDEX i2;

CREATE UNIQUE INDEX i2 ON u (a) WHERE true;

-- Non-immutable functions in an arbiter predicate are ok if there is
-- a pseudo-partial index.
INSERT INTO u VALUES (1, 2)
ON CONFLICT (a) WHERE b < (CASE WHEN now() > '1980-01-01' THEN 0 ELSE 100 END) DO NOTHING;

DROP INDEX i2;

DELETE FROM u;

-- Tests for ON CONFLICT DO UPDATE.

-- Error if no arbiter predicate is specified.
INSERT INTO u VALUES (1, 1) ON CONFLICT (a) DO UPDATE SET b = 10;

-- Error if the arbiter predicate does not imply the partial index predicate.
INSERT INTO u VALUES (1, 1) ON CONFLICT (a) WHERE b < 0 DO UPDATE SET b = 10;

CREATE UNIQUE INDEX i2 ON u (a) WHERE b < 0;

-- Error if the arbiter predicate does not imply the partial index predicate.
INSERT INTO u VALUES (1, 1) ON CONFLICT (a) WHERE b < 0 AND b > 0 DO UPDATE SET b = 10;

DROP INDEX i2;

-- Inserting a row not contained in the unique index succeeds.
INSERT INTO u VALUES (1, -1) ON CONFLICT (a) WHERE b > 0 DO UPDATE SET b = -10;

SELECT * FROM u ORDER BY a, b;

-- Inserting a non-conflicting row succeeds.
INSERT INTO u VALUES (1, 1) ON CONFLICT (a) WHERE b > 0 DO UPDATE SET b = 10;

SELECT * FROM u ORDER BY a, b;

-- Inserting rows that aren't contained by the unique index succeeds.
INSERT INTO u VALUES (1, -10), (1, -100) ON CONFLICT (a) WHERE b > 0 DO UPDATE SET b = -11;
INSERT INTO u VALUES (1, -1000) ON CONFLICT (a) WHERE b > 0 DO UPDATE SET b = -11;

SELECT * FROM u ORDER BY a, b;

DELETE FROM u WHERE b IN (-10, -100, -1000);

-- Inserting one row conflicting and one non-conflicting row updates the first
-- and inserts the second.
INSERT INTO u VALUES (1, 10), (3, 3) ON CONFLICT (a) WHERE b > 0 DO UPDATE SET b = 100;

SELECT * FROM u ORDER BY a, b;

-- Inserting multiple rows that conflict with each other errors.
INSERT INTO u VALUES (4, 4), (4, 40) ON CONFLICT (a) WHERE b > 0 DO UPDATE SET b = 300;

-- Conflicting rows that satisfy the UPDATE WHERE clause should be updated. Conflicting
-- rows that don't satisfy the UPDATE WHERE clause should be ignored.
INSERT INTO u VALUES (1, 11), (3, 33) ON CONFLICT (a) WHERE b > 0 DO UPDATE SET b = 10 WHERE u.a = 1;

SELECT * FROM u ORDER BY a, b;

CREATE UNIQUE INDEX i2 ON u (a) WHERE b < 0;

-- There can be duplicate key errors from unique partial indexes that are not
-- arbiters.
INSERT INTO u VALUES (1, -1) ON CONFLICT (a) WHERE b > 0 DO UPDATE SET a = 100;

DROP INDEX i2;

DELETE from u;

DROP TABLE u;

-- Test partial indexes with joins.

CREATE TABLE join_small (m INT, n INT);
CREATE TABLE join_large (i INT, s TEXT);
CREATE INDEX ON join_large (i) WHERE s IN ('foo', 'bar', 'baz');

INSERT INTO join_small VALUES (1, 1), (2, 2), (3, 3);
INSERT INTO join_large VALUES (1, 'foo'), (2, 'not'), (3, 'bar'), (4, 'not');

SELECT m FROM join_small JOIN join_large ON n = i AND s IN ('foo', 'bar', 'baz') ORDER BY m;

SELECT m FROM join_small JOIN join_large ON n = i AND s = 'foo';

-- A semi-join whose filter matches the partial index predicate.
SELECT m FROM join_small WHERE EXISTS (SELECT 1 FROM join_large WHERE n = i AND s IN ('foo', 'bar', 'baz')) ORDER BY m;

-- An anti-join whose filter matches the partial index predicate.
SELECT m FROM join_small WHERE NOT EXISTS (SELECT 1 FROM join_large WHERE n = i AND s IN ('foo', 'bar', 'baz'));

DROP TABLE join_large;
DROP TABLE join_small;

-- Updates and Upserts with a partial index.

CREATE TABLE prune (
    a INT PRIMARY KEY,
    b INT,
    c INT,
    d INT
);
CREATE INDEX idx ON prune (b) WHERE c > 0;

INSERT INTO prune (a, b, c, d) VALUES (1, 2, 3, 4);

-- Test that an update is successful when the update does not need idx.
UPDATE prune SET d = d + 1 WHERE a = 1;

SELECT * FROM prune WHERE c > 0;

-- Test that an upsert is successful when the update does not need idx.
INSERT INTO prune (a, d) VALUES (1, 6) ON CONFLICT (a) DO UPDATE SET d = excluded.d;

SELECT * FROM prune WHERE c > 0;

-- Test that an upsert is successful when the update does not need idx.
INSERT INTO prune (a, d) VALUES (1, 6) ON CONFLICT (a) DO UPDATE SET d = 7;

SELECT * FROM prune WHERE c > 0;

DROP TABLE prune;

CREATE TABLE t52318 (
    a INT PRIMARY KEY,
    b INT
);
CREATE INDEX ON t52318 (a);

BEGIN;
CREATE INDEX i ON t52318 (a) WHERE b > 5;

INSERT INTO t52318 (a, b) VALUES (1, 1), (6, 6);

SELECT * FROM t52318 WHERE b > 5;

UPDATE t52318 SET b = b + 1;

SELECT * FROM t52318 WHERE b > 5;

DELETE FROM t52318;

COMMIT;

DROP TABLE t52318;

-- Regression tests for #52702.

CREATE TABLE t52702 (
    a INT,
    b INT
);
CREATE INDEX t52702_true ON t52702 (a) WHERE 1 = 1;
CREATE INDEX t52702_false ON t52702 (a) WHERE 1 = 2;

SELECT * FROM t52702;
SELECT * FROM t52702 WHERE true;
SELECT * FROM t52702 WHERE 1 = 1;
SELECT * FROM t52702 WHERE 's' = 's';
SELECT * FROM t52702 WHERE b = 1;
SELECT * FROM t52702 WHERE false;

SELECT * FROM t52702 WHERE 1 = 2;
SELECT * FROM t52702 WHERE 's' = 't';

DROP TABLE t52702;

-- Regression test for #53922.

CREATE TABLE t53922 (
    a INT NOT NULL
);
CREATE UNIQUE INDEX ON t53922 (a) WHERE a > 10;

INSERT INTO t53922 VALUES (1), (2), (3), (3);

SELECT distinct(a) FROM t53922 ORDER BY a;

DROP TABLE t53922;

-- Regression tests for #54649.

CREATE TABLE t54649_a (
  i INT,
  b BOOL
);
CREATE INDEX ON t54649_a (i) WHERE b;

SELECT i FROM t54649_a WHERE (NULL OR b) OR b;

DROP TABLE t54649_a;

CREATE TABLE t54649_b (
  i INT,
  b BOOL,
  c BOOL
);
CREATE INDEX ON t54649_b (i) WHERE (b OR NULL) OR b;

SELECT i FROM t54649_b WHERE c;

DROP TABLE t54649_b;

-- Regression test for #55387.

CREATE TABLE t55387 (
  k INT PRIMARY KEY,
  a INT,
  b INT
);
CREATE INDEX ON t55387 (a) WHERE a > 1;
CREATE INDEX ON t55387 (b) WHERE b > 2;
INSERT INTO t55387 VALUES (1, 1, 5);

SELECT k FROM t55387 WHERE a > 1 AND b > 3;

DROP TABLE t55387;

-- Regression test for #55672.

CREATE TABLE t55672_a (
    a INT PRIMARY KEY,
    t TIMESTAMPTZ DEFAULT NULL
);
CREATE UNIQUE INDEX ON t55672_a (a) WHERE t is NULL;

CREATE TABLE t55672_b (
    b INT PRIMARY KEY,
    a INT NOT NULL REFERENCES t55672_a (a)
);

INSERT INTO t55672_a (a) VALUES (1);

INSERT INTO t55672_b (b,a) VALUES (1,1);

INSERT INTO t55672_a (a, t) VALUES (2, now());

INSERT INTO t55672_b (b,a) VALUES (2,2);

DROP TABLE t55672_b;
DROP TABLE t55672_a;

-- Regression test for #58390.

CREATE TABLE t58390 (
  a INT PRIMARY KEY,
  b INT NOT NULL,
  c INT
);
CREATE INDEX ON t58390 (c) WHERE a = 1 OR b = 1;

DROP TABLE t58390;

-- Regression test for #61414.

CREATE TABLE t61414_a (
  k INT PRIMARY KEY
);

CREATE TABLE t61414_b (
  k INT PRIMARY KEY,
  a TEXT,
  b INT REFERENCES t61414_a(k)
);
CREATE UNIQUE INDEX ON t61414_b (a, b);
CREATE INDEX ON t61414_b (a) WHERE a = 'x';

INSERT INTO t61414_a VALUES (2);

INSERT INTO t61414_b (k, a, b)
VALUES (1, 'a', 2)
ON CONFLICT (a, b) DO UPDATE SET a = excluded.a
WHERE t61414_b.a = 'x'
RETURNING k;

DROP TABLE t61414_b;
DROP TABLE t61414_a;

-- Regression test for #61284 (ambiguous column errors in UPDATE FROM).

CREATE TABLE t61284 (
  a INT
);
CREATE INDEX ON t61284 (a) WHERE a > 0;

UPDATE t61284 SET a = v.a FROM (VALUES (1), (2)) AS v(a) WHERE t61284.a = v.a;

DROP TABLE t61284;

-- Regression test for #74385. Correctly maintain multiple partial indexes with
-- the same predicate.

CREATE TABLE t74385 (
  k INT PRIMARY KEY,
  a TEXT,
  b TEXT,
  c TEXT
);
CREATE INDEX b_idx ON t74385 (b) WHERE c IS NULL;
CREATE INDEX a_idx ON t74385 (a) WHERE c IS NULL;
INSERT INTO t74385 (k, a, b, c) VALUES (10, 'a', 'b', NULL);
UPDATE t74385 SET b = NULL;

SELECT * FROM t74385
WHERE b = 'b' AND c IS NULL;

DROP TABLE t74385;

-- Regression test for #79613.

CREATE TABLE t79613 (i INT PRIMARY KEY);

BEGIN;
ALTER TABLE t79613 ADD COLUMN k INT DEFAULT 1;
CREATE INDEX idx ON t79613(i) WHERE (k > 1);
ROLLBACK;

BEGIN;
ALTER TABLE t79613 ADD COLUMN k INT DEFAULT 1;
CREATE UNIQUE INDEX idx ON t79613(i) WHERE (k > 1);
ROLLBACK;

DROP TABLE t79613;

BEGIN;
CREATE TABLE t79613 (i INT PRIMARY KEY);
ALTER TABLE t79613 ADD COLUMN k INT DEFAULT 1;
CREATE INDEX idx ON t79613(i) WHERE (k > 1);
COMMIT;
SELECT * FROM t79613;
DROP TABLE t79613;

BEGIN;
CREATE TABLE t79613 (i INT PRIMARY KEY);
ALTER TABLE t79613 ADD COLUMN k INT DEFAULT 1;
CREATE UNIQUE INDEX idx ON t79613(i) WHERE (k > 1);
COMMIT;
SELECT * FROM t79613;
DROP TABLE t79613;

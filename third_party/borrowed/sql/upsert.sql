-- From https://github.com/cockroachdb/cockroach/blob/v23.2.15/pkg/sql/logictest/testdata/logic_test/upsert
-- Modified by the Tenax authors: only statements that PostgreSQL has, in PostgreSQL's syntax.
-- The Business Source License of the original (see BSL.txt) changed to the Apache License 2.0 on 2026-10-01.

CREATE TABLE ex(
  foo INT PRIMARY KEY,
  bar INT UNIQUE,
  baz INT
);

INSERT INTO ex(foo,bar,baz) VALUES (1,1,1);

INSERT INTO ex(foo,bar,baz) VALUES (1,1,1) ON CONFLICT DO NOTHING;

INSERT INTO ex(foo,bar,baz) VALUES (2,1,1) ON CONFLICT DO NOTHING;

-- Do not insert conflicting first and last rows.
INSERT INTO ex(foo,bar,baz) VALUES (1,2,1), (3,2,2), (6,6,2), (2,1,1) ON CONFLICT DO NOTHING;

SELECT * from ex ORDER BY foo;

INSERT INTO ex(foo,bar,baz) VALUES (4,3,1), (5,2,1) ON CONFLICT DO NOTHING RETURNING *;

DROP TABLE ex;

CREATE TABLE ex2(
  a INT PRIMARY KEY,
  b INT UNIQUE,
  c INT,
  d INT,
  e INT,
  UNIQUE (c,d)
);

INSERT INTO ex2(a,b,c,d,e) VALUES (0,0,0,0,0);

INSERT INTO ex2(a,b,c,d,e) VALUES (1,0,1,1,0), (2,4,0,0,5) ON CONFLICT DO NOTHING;

INSERT INTO ex2(a,b,c,d,e) VALUES (3,4,5,6,7), (8,9,10,11,12), (13,14,15,16,17) ON CONFLICT DO NOTHING;

INSERT INTO ex2(a,b,c,d,e) VALUES (3,4,5,6,7), (8,9,10,11,12) ON CONFLICT DO NOTHING;

DROP TABLE ex2;

CREATE TABLE no_unique(
  a INT,
  b INT
);

INSERT INTO no_unique(a,b) VALUES (1,2);

INSERT INTO no_unique(a,b) VALUES (1,2) ON CONFLICT DO NOTHING;

INSERT INTO no_unique(a,b) VALUES (1,2), (1,3), (3,2) ON CONFLICT DO NOTHING;

SELECT * from no_unique ORDER BY a, b;

INSERT INTO no_unique(a,b) VALUES (1,2), (1,2), (1,2) ON CONFLICT DO NOTHING;

DROP TABLE no_unique;

CREATE TABLE kv (
  k INT PRIMARY KEY,
  v INT
);

INSERT INTO kv VALUES (1, 1), (2, 2), (3, 3) ON CONFLICT (k) DO UPDATE SET v = excluded.v;

SELECT * FROM kv ORDER BY (k, v);

INSERT INTO kv VALUES (4, 4), (2, 5), (6, 6) ON CONFLICT (k) DO UPDATE SET v = 1, v = 1;

INSERT INTO kv VALUES (4, 4), (2, 5), (6, 6) ON CONFLICT (k) DO UPDATE SET v = excluded.v;

INSERT INTO kv VALUES (7, 7), (3, 8), (9, 9) ON CONFLICT (k) DO UPDATE SET v = excluded.v;

INSERT INTO kv VALUES (1, 10) ON CONFLICT (k) DO UPDATE SET v = (SELECT CAST(sum(k) AS INT) FROM kv);

INSERT INTO kv VALUES (4, 10) ON CONFLICT (k) DO UPDATE SET v = v + 1;

INSERT INTO kv VALUES (4, 10) ON CONFLICT (k) DO UPDATE SET v = kv.v + 20;

INSERT INTO kv VALUES (2, 10) ON CONFLICT (k) DO UPDATE SET k = 3, v = 10;

INSERT INTO kv VALUES (9, 9) ON CONFLICT (k) DO UPDATE SET (k, v) = (excluded.k + 2, excluded.v + 3);

INSERT INTO kv VALUES (10, 10) ON CONFLICT (k) DO UPDATE SET v = excluded.v;

INSERT INTO kv VALUES (10, 11), (10, 12) ON CONFLICT (k) DO UPDATE SET v = excluded.v;

INSERT INTO kv VALUES (11, 11), (10, 13) ON CONFLICT (k) DO UPDATE SET v = excluded.v RETURNING k, v;

INSERT INTO kv VALUES (11) ON CONFLICT (k) DO UPDATE SET v = excluded.v RETURNING k;

INSERT INTO kv VALUES (11, 12) ON CONFLICT (k) DO UPDATE SET v = excluded.v RETURNING v;

INSERT INTO kv VALUES (13, 13), (7, 8) ON CONFLICT (k) DO NOTHING RETURNING *;

INSERT INTO kv VALUES (13, 13), (7, 8) ON CONFLICT DO NOTHING;

INSERT INTO kv VALUES (14, 14), (13, 15) ON CONFLICT (k) DO UPDATE SET v = excluded.v + 1;

INSERT INTO kv VALUES (15, 15), (14, 16) ON CONFLICT (k) DO UPDATE SET k = excluded.k * 10;

INSERT INTO kv VALUES (16, 16), (15, 17) ON CONFLICT (k) DO UPDATE SET k = excluded.k * 10, v = excluded.v;

SELECT * FROM kv ORDER BY (k, v);

INSERT INTO kv(k) VALUES (6), (8) ON CONFLICT (k) DO UPDATE SET k = excluded.k RETURNING k,v;

INSERT INTO kv VALUES (10, 10), (11, 11) ON CONFLICT (k) DO UPDATE SET v = excluded.v RETURNING *;

INSERT INTO kv VALUES (10, 2), (11, 3) ON CONFLICT (k) DO UPDATE SET v = excluded.v + kv.v RETURNING *;

INSERT INTO kv VALUES (10, 14), (15, 15) ON CONFLICT (k) DO NOTHING RETURNING *;

DROP TABLE kv;

CREATE TABLE abc (
  a INT,
  b INT,
  c INT DEFAULT 7,
  PRIMARY KEY (a, b)
);
CREATE INDEX y ON abc (b);
CREATE UNIQUE INDEX z ON abc (c);

INSERT INTO abc (a, c) VALUES (1, 1) ON CONFLICT (a, b) DO UPDATE SET c = excluded.c;

INSERT INTO abc (b, c) VALUES (1, 1) ON CONFLICT (a, b) DO UPDATE SET c = excluded.c;

INSERT INTO abc VALUES (1, 2, 3);

INSERT INTO abc VALUES (1, 2, 3) ON CONFLICT (c) DO UPDATE SET a = 4;

SELECT * FROM abc;

INSERT INTO abc VALUES (1, 2, 3) ON CONFLICT (c) DO UPDATE SET b = 5;

INSERT INTO abc VALUES (1, 2, 3) ON CONFLICT (c) DO UPDATE SET c = 6;

SELECT * FROM abc;

INSERT INTO abc (a, b) VALUES (1, 2) ON CONFLICT (a, b) DO UPDATE SET a = 1, b = 2;

INSERT INTO abc (a, b) VALUES (4, 5) ON CONFLICT (a, b) DO UPDATE SET a = 7, b = 8;

SELECT * FROM abc ORDER BY (a, b, c);

DELETE FROM abc where a = 1;

INSERT INTO abc VALUES (1, 2) ON CONFLICT (a, b) DO UPDATE SET c = excluded.c;

SELECT * FROM abc ORDER BY (a, b, c);

INSERT INTO abc VALUES (1, 2, 5) ON CONFLICT (a, b) DO UPDATE SET c = excluded.c;

SELECT * FROM abc ORDER BY (a, b, c);

INSERT INTO abc VALUES (1, 2) ON CONFLICT (a, b) DO UPDATE SET c = excluded.c;

SELECT * FROM abc ORDER BY (a, b, c);

DELETE FROM abc where a = 1;

INSERT INTO abc VALUES (7, 8, 9) ON CONFLICT (a, b) DO UPDATE SET c = DEFAULT;

SELECT * FROM abc ORDER BY (a, b, c);

DROP TABLE abc;

CREATE TABLE excluded (a INT PRIMARY KEY, b INT);

INSERT INTO excluded VALUES (1, 1) ON CONFLICT (a) DO UPDATE SET b = excluded.b;

DROP TABLE excluded;

-- Tests for upsert/on conflict returning
CREATE TABLE upsert_returning (a INT PRIMARY KEY, b INT, c INT, d INT DEFAULT -1);

INSERT INTO upsert_returning VALUES (1, 1, NULL);

-- Handle INSERT ... ON CONFLICT ... RETURNING
INSERT INTO upsert_returning (a, c) VALUES (1, 1), (2, 2) ON CONFLICT (a) DO UPDATE SET c = excluded.c RETURNING *;

-- Handle INSERT ... ON CONFLICT DO NOTHING ... RETURNING
INSERT INTO upsert_returning (a, c) VALUES (1, 1), (3, 3) ON CONFLICT (a) DO NOTHING RETURNING *;

-- Handle UPSERT ... RETURNING
INSERT INTO upsert_returning (a, c) VALUES (1, 10), (3, 30) ON CONFLICT (a) DO UPDATE SET c = excluded.c RETURNING *;

-- Ensure returned values are inserted values after conflict resolution
SELECT b FROM upsert_returning WHERE a = 1;

INSERT INTO upsert_returning (a, b) VALUES (1, 1) ON CONFLICT (a) DO UPDATE SET b = excluded.b + upsert_returning.b + 1 RETURNING b;

-- Handle expressions within returning clause
INSERT INTO upsert_returning (a, b) VALUES (1, 2), (2, 3), (4, 3) ON CONFLICT (a) DO UPDATE SET b = excluded.b RETURNING a+b+d;

-- Handle upsert with autocommit
INSERT INTO upsert_returning VALUES (1, 2, 3, 4), (5, 6, 7, 8) ON CONFLICT (a) DO UPDATE SET b = excluded.b, c = excluded.c, d = excluded.d RETURNING *;

-- Handle upsert without autocommit
BEGIN;

INSERT INTO upsert_returning VALUES (1, 5, 4, 3), (6, 5, 4, 3) ON CONFLICT (a) DO UPDATE SET b = excluded.b, c = excluded.c, d = excluded.d RETURNING *;

COMMIT;

DROP TABLE upsert_returning;

CREATE TABLE issue_6710 (a INT PRIMARY KEY, b TEXT, c INT);

INSERT INTO issue_6710 (a, b) VALUES (1, 'foo'), (2, 'bar');

INSERT INTO issue_6710 (a, b) VALUES (1, 'test1'), (2, 'test2') ON CONFLICT (a) DO UPDATE SET b = excluded.b;

SELECT a, b from issue_6710;

DROP TABLE issue_6710;

CREATE TABLE issue_13962 (a INT PRIMARY KEY, b INT, c INT);

INSERT INTO issue_13962 VALUES (1, 1, 1);

INSERT INTO issue_13962 VALUES (1, 2, 2) ON CONFLICT (a) DO UPDATE SET b = excluded.b;

SELECT * FROM issue_13962;

DROP TABLE issue_13962;

CREATE TABLE issue_14052 (a INT PRIMARY KEY, b INT, c INT);

INSERT INTO issue_14052 (a, b) VALUES (1, 1), (2, 2);

INSERT INTO issue_14052 (a, c) (SELECT a, b from issue_14052) ON CONFLICT (a) DO UPDATE SET c = excluded.c;

DROP TABLE issue_14052;

CREATE TABLE issue_14052_2 (
  id SERIAL PRIMARY KEY,
  name VARCHAR(255),
  createdAt INT,
  updatedAt INT
);

INSERT INTO issue_14052_2 (id, name, createdAt, updatedAt) VALUES
  (1, 'original', 1, 1);

-- createdAt is not in the ON CONFLICT clause.
INSERT INTO issue_14052_2 (id, name, createdAt, updatedAt) VALUES
  (1, 'UPDATED', 2, 2)
ON CONFLICT (id) DO UPDATE
  SET id = excluded.id, name = excluded.name, updatedAt = excluded.updatedAt;

SELECT * FROM issue_14052_2;

INSERT INTO issue_14052_2 (id, name, createdAt, updatedAt) VALUES
  (1, 'FOO', 3, 3)
ON CONFLICT (id) DO UPDATE
  SET id = excluded.id, name = excluded.name, name = excluded.name, name = excluded.name;

-- All clauses in the set are of the form x = excluded.x.
INSERT INTO issue_14052_2 (id, name, createdAt, updatedAt) VALUES
  (1, 'BAR', 4, 5)
ON CONFLICT (id) DO UPDATE
  SET name = excluded.name, createdAt = excluded.updatedAt, updatedAt = excluded.updatedAt;

SELECT * FROM issue_14052_2;

DROP TABLE issue_14052_2;

-- Make sure the column types are propagated when type checking the ON CONFLICT
-- expressions. See #16873.
CREATE TABLE issue_16873 (col int PRIMARY KEY, date TIMESTAMP);

-- n.b. the fully-qualified names below are required, as there are two providers of
-- the column named `col` here, the original table and the `excluded` pseudo-table.
INSERT INTO issue_16873 VALUES (1,clock_timestamp())
ON CONFLICT (col) DO UPDATE SET date = clock_timestamp() WHERE issue_16873.col = 1;

INSERT INTO issue_16873 VALUES (1,clock_timestamp())
ON CONFLICT (col) DO UPDATE SET date = clock_timestamp() WHERE issue_16873.col = 1;

DROP TABLE issue_16873;

-- For #17339.  Support WHERE clause in ON CONFLICT handling.
CREATE TABLE issue_17339 (a int primary key, b int);

INSERT INTO issue_17339 VALUES (1, 1), (2, 0);

INSERT INTO issue_17339 VALUES (1, 0), (2, 2)
ON CONFLICT (a) DO UPDATE SET b = excluded.b WHERE excluded.b > issue_17339.b;

SELECT * FROM issue_17339 ORDER BY a;

INSERT INTO issue_17339 VALUES (1, 0), (2, 1)
ON CONFLICT (a) DO UPDATE SET b = excluded.b WHERE TRUE;

SELECT * FROM issue_17339 ORDER BY a;

DROP TABLE issue_17339;

CREATE TABLE tu (a INT PRIMARY KEY, b INT, c INT, d INT);
INSERT INTO tu VALUES (1, 2, 3, 4);

INSERT INTO tu VALUES (1, NULL, NULL, NULL) ON CONFLICT (a) DO UPDATE SET b = excluded.b, c = excluded.c, d = excluded.d;

SELECT * FROM tu;

DROP TABLE tu;

CREATE TABLE ab(
    a INT PRIMARY KEY,
    b INT, CHECK (b < 1)
);

INSERT INTO ab(a, b) VALUES (1, 0);

INSERT INTO ab(a, b) VALUES (1, 0) ON CONFLICT(a) DO UPDATE SET b=12312313;

INSERT INTO ab(a, b) VALUES (1, 0) ON CONFLICT(a) DO UPDATE SET b=-1;

DROP TABLE ab;

CREATE TABLE abc_check(
    a INT PRIMARY KEY,
    b INT,
    c INT,
    CHECK (b < 1),
    CHECK (c > 1)
);

INSERT INTO abc_check(a, b, c) VALUES (1, 0, 2);

INSERT INTO abc_check(a, b, c) VALUES (1, 0, 2) ON CONFLICT(a) DO UPDATE SET b=12312313;

INSERT INTO abc_check(a, b, c) VALUES (1, 0, 2) ON CONFLICT(a) DO UPDATE SET (b, c) = (1, 1);

INSERT INTO abc_check(a, b, c) VALUES (1, 0, 2) ON CONFLICT(a) DO UPDATE SET (b, c) = (-1, 1);

INSERT INTO abc_check(a, b, c) VALUES (2, 0, 3);

INSERT INTO abc_check(c, a, b) VALUES (3, 2, 0) ON CONFLICT(a) DO UPDATE SET b=12312313;

INSERT INTO abc_check(a, c) VALUES (2, 3) ON CONFLICT(a) DO UPDATE SET b=12312313;

INSERT INTO abc_check(a, c) VALUES (2, 3) ON CONFLICT(a) DO UPDATE SET c=1;

INSERT INTO abc_check(c, a) VALUES (3, 2) ON CONFLICT(a) DO UPDATE SET c=1;

INSERT INTO abc_check(c, a) VALUES (3, 2) ON CONFLICT(a) DO UPDATE SET b=123123123;

INSERT INTO abc_check(c, a) VALUES (3, 2) ON CONFLICT(a) DO UPDATE SET b=123123123;

DROP TABLE abc_check;

CREATE TABLE IF NOT EXISTS example (
  id SERIAL PRIMARY KEY
 ,value TEXT NOT NULL
);

INSERT INTO example (value) VALUES ('foo') ON CONFLICT (id) DO UPDATE SET value = excluded.value RETURNING id > 0;

DROP TABLE example;

-- Verification of column constraints vs CHECK handling. The column
-- constraint verification must take place first.
--
-- This test requires that the error message for a CHECK constraint
-- validation error be different than a column validation error. So we
-- test the former first, as a sanity check.
CREATE TABLE tn(x INT NULL CHECK(x IS NOT NULL), y CHAR(4) CHECK(length(y) < 4));

INSERT INTO tn (x) VALUES (NULL);

INSERT INTO tn (y) VALUES ('abcd');

DROP TABLE tn;

-- Now we test that the column validation occurs before the CHECK constraint.
CREATE TABLE tn2(x INT NOT NULL CHECK(x IS NOT NULL), y CHAR(3) CHECK(length(y) < 4));

INSERT INTO tn2 (x) VALUES (NULL);

INSERT INTO tn2 (x, y) VALUES (123, 'abcd');

DROP TABLE tn2;

CREATE TABLE t29494(x INT);
INSERT INTO t29494 VALUES (12);

BEGIN;
ALTER TABLE t29494 ADD COLUMN y INT NOT NULL DEFAULT 123;

-- Check that the new column is not usable in RETURNING
INSERT INTO t29494 (x) VALUES (123) RETURNING y;

ROLLBACK;
BEGIN;
ALTER TABLE t29494 ADD COLUMN y INT NOT NULL DEFAULT 123;

ROLLBACK;

BEGIN;
ALTER TABLE t29494 ADD COLUMN y INT NOT NULL DEFAULT 123;

INSERT INTO t29494 (x) VALUES (12) RETURNING *;

INSERT INTO t29494 (x) VALUES (123) RETURNING *;

COMMIT;

DROP TABLE t29494;

CREATE TABLE t29497(x INT PRIMARY KEY);

BEGIN;
ALTER TABLE t29497 ADD COLUMN y INT NOT NULL DEFAULT 123;

INSERT INTO t29497 VALUES (1, 2) ON CONFLICT (x) DO UPDATE SET y = excluded.y;

ROLLBACK;

BEGIN;
ALTER TABLE t29497 ADD COLUMN y INT NOT NULL DEFAULT 123;

INSERT INTO t29497(x) VALUES (1) ON CONFLICT (x) DO UPDATE SET y = 456;

ROLLBACK;

DROP TABLE t29497;

CREATE TABLE t32762(x INT, y INT, UNIQUE (x,y), CONSTRAINT y_not_null CHECK (y IS NOT NULL));

INSERT INTO t32762(x,y) VALUES (1,2) ON CONFLICT (x,y) DO UPDATE SET x = t32762.x;

INSERT INTO t32762(x,y) VALUES (1,2) ON CONFLICT (x,y) DO UPDATE SET x = t32762.x;

DROP TABLE t32762;

CREATE TABLE ex33313(foo INT PRIMARY KEY, bar INT UNIQUE, baz INT);
INSERT INTO ex33313 VALUES (1,1,1);

INSERT INTO ex33313(foo,bar,baz) VALUES (1,2,1), (3,2,2) ON CONFLICT DO NOTHING;

SELECT * FROM ex33313 ORDER BY foo;

DROP TABLE ex33313;

CREATE TABLE test35040(a INT PRIMARY KEY, b INT NOT NULL, c INT2);

INSERT INTO test35040(a,b) VALUES(0,0) ON CONFLICT(a) DO UPDATE SET b = NULL;

INSERT INTO test35040(a,b) VALUES(0,0) ON CONFLICT(a) DO UPDATE SET b = NULL;

INSERT INTO test35040(a,b) VALUES (0,1) ON CONFLICT(a) DO UPDATE SET c = 111111111;

DROP TABLE test35040;

-- ------------------------------------------------------------------------------
-- Regression for #35364.
-- ------------------------------------------------------------------------------
CREATE TABLE t35364(x INT PRIMARY KEY, y DECIMAL(10,1) CHECK(y >= 8.0));
CREATE UNIQUE INDEX ON t35364 (y);

INSERT INTO t35364(x, y) VALUES (1, 10.2);

-- 10.18 should be mapped to 10.2 so that the conflict can be detected, and
-- 7.95 should be mapped to 8.0 so that the check constraint will pass.
INSERT INTO t35364(x, y) VALUES (2, 10.18) ON CONFLICT (y) DO UPDATE SET y=7.95;

SELECT * FROM t35364;

DROP TABLE t35364;

-- Check UPSERT syntax.
CREATE TABLE t35364(
    x DECIMAL(10,0) CHECK (x >= 0) PRIMARY KEY,
    y DECIMAL(10,0) CHECK (y >= 0)
);

INSERT INTO t35364 (x) VALUES (-0.1) ON CONFLICT (x) DO UPDATE SET x = excluded.x;

SELECT * FROM t35364;

INSERT INTO t35364 (x, y) VALUES (-0.2, -0.3) ON CONFLICT (x) DO UPDATE SET y = excluded.y;

SELECT * FROM t35364;

INSERT INTO t35364 (x, y) VALUES (1.5, 2.5) ON CONFLICT (x) DO UPDATE SET y = excluded.y;

SELECT * FROM t35364;

INSERT INTO t35364 (x) VALUES (1.5) ON CONFLICT (x) DO UPDATE SET x=2.5, y=3.5;

SELECT * FROM t35364;

DROP TABLE t35364;

-- ------------------------------------------------------------------------------
-- Regression for #35970.
-- ------------------------------------------------------------------------------
CREATE TABLE table35970 (
    a DECIMAL(10,1) PRIMARY KEY,
    b DECIMAL(10,1),
    c DECIMAL(10,0)
);

INSERT INTO table35970 (a) VALUES (1.5) ON CONFLICT (a) DO UPDATE SET a = excluded.a RETURNING b;

INSERT INTO table35970 VALUES (1.5, 1.5, NULL)
ON CONFLICT (a)
DO UPDATE SET c = table35970.a+1
RETURNING b;

DROP TABLE table35970;

-- ------------------------------------------------------------------------------
-- Regression for #38627: make sure that UPSERTs in the presence of column
-- mutations don't cause problems.
-- ------------------------------------------------------------------------------

CREATE TABLE table38627 (a INT PRIMARY KEY, b INT);
INSERT INTO table38627 VALUES(1,1);

BEGIN;
ALTER TABLE table38627 ADD COLUMN c INT NOT NULL DEFAULT 5;

INSERT INTO table38627 SELECT * FROM table38627 WHERE a=1 ON CONFLICT (a) DO UPDATE SET b = excluded.b, c = excluded.c;

SELECT * from table38627;

COMMIT;

SELECT * from table38627;

DROP TABLE table38627;

-- ------------------------------------------------------------------------------
-- Regression for #44466.
-- ------------------------------------------------------------------------------
CREATE TABLE t44466 (c0 INT PRIMARY KEY, c1 BOOL, c2 INT UNIQUE);

INSERT INTO t44466 (c0) VALUES (0);

INSERT INTO t44466 (c2, c0) VALUES (0, 0), (1, 0) ON CONFLICT (c0) DO UPDATE SET c2 = excluded.c2;

DROP TABLE t44466;

-- ------------------------------------------------------------------------------
-- Regression for #46395.
-- ------------------------------------------------------------------------------
CREATE TABLE t46395(c0 INT UNIQUE DEFAULT 0, c1 INT);

INSERT INTO t46395(c1) VALUES (0), (1) ON CONFLICT (c0) DO NOTHING;

DROP TABLE t46395;

-- ------------------------------------------------------------------------------
-- Duplicate primary key inputs.
-- ------------------------------------------------------------------------------
-- Start with no secondary index present.
CREATE TABLE tdup (x INT PRIMARY KEY, y INT, z INT);

INSERT INTO tdup VALUES (1, 1, 1);

INSERT INTO tdup VALUES (1, 2, 1), (1, 3, 1) ON CONFLICT (x) DO UPDATE SET z=1;

-- Add secondary index and verify that same error occurs.
CREATE UNIQUE INDEX ON tdup (y);

INSERT INTO tdup VALUES (1, 2, 1), (1, 3, 1) ON CONFLICT (x) DO UPDATE SET z=1;

-- Verify that duplicate insert into secondary fails with regular conflict error.
INSERT INTO tdup VALUES (2, 2, 2), (3, 2, 2) ON CONFLICT (x) DO UPDATE SET z=1;

DROP TABLE tdup;

-- ------------------------------------------------------------------------------
-- Duplicate secondary key inputs.
-- ------------------------------------------------------------------------------
CREATE TABLE tdup (x INT PRIMARY KEY, y INT, z INT, UNIQUE (y, z));

INSERT INTO tdup VALUES (1, 1, 1);

INSERT INTO tdup VALUES (2, 2, 2), (3, 2, 2) ON CONFLICT (z, y) DO UPDATE SET z=1;

-- Verify that NULL values are not treated as duplicates.
INSERT INTO tdup
VALUES (2, 2, NULL), (3, 2, NULL), (4, NULL, NULL), (5, NULL, NULL)
ON CONFLICT (z, y) DO UPDATE SET z=1;

SELECT * FROM tdup;

-- Verify that duplicate secondary key fails with regular conflict error.
INSERT INTO tdup VALUES (6, 1, 1), (7, 1, 2) ON CONFLICT (y, z) DO UPDATE SET z=2;

-- With constant grouping columns (no error).
INSERT INTO tdup SELECT 6, 2, z FROM tdup WHERE z=1
ON CONFLICT (y, z) DO UPDATE SET z=2;

SELECT * FROM tdup;

-- With constant grouping columns (error).
INSERT INTO tdup SELECT 6, 2, z FROM tdup WHERE z=1
ON CONFLICT (y, z) DO UPDATE SET z=2;

-- With constant nullable grouping columns.
INSERT INTO tdup SELECT x+100, y, y+1 FROM tdup WHERE z IS NULL
ON CONFLICT (y, z) DO UPDATE SET z=3;

DROP TABLE tdup;

-- ------------------------------------------------------------------------------
-- Duplicate ordered inputs.
-- ------------------------------------------------------------------------------
CREATE TABLE target (a INT PRIMARY KEY, b INT, c INT, UNIQUE (b, c));

CREATE TABLE source (x INT PRIMARY KEY, y INT, z INT);
CREATE INDEX ON source (y, z);

INSERT INTO source
VALUES (1, 1, 1), (2, 1, 1), (3, 1, NULL), (4, 1, NULL), (5, NULL, NULL), (6, NULL, NULL);

INSERT INTO target SELECT x, y, z FROM source ON CONFLICT (b, c) DO UPDATE SET b=5;

-- Ensure that NULL values are treated as distinct.
INSERT INTO target SELECT x, y, z FROM source WHERE (y IS NULL OR y > 0) AND x <> 1
ON CONFLICT (b, c) DO UPDATE SET b=5;

SELECT * FROM target;

DROP TABLE source;

DROP TABLE target;

-- ------------------------------------------------------------------------------
-- DO NOTHING with duplicate inputs.
-- ------------------------------------------------------------------------------
CREATE TABLE target (x INT PRIMARY KEY, y INT, z INT, UNIQUE (y, z));

CREATE TABLE source (a INT, b INT, c INT);

-- NULL values are never considered to be duplicates.
INSERT INTO source
VALUES
    (1, 1, 2),
    (1, 2, 1),
    (1, 2, 2),
    (2, 3, 3),
    (4, 1, NULL),
    (5, 1, NULL),
    (6, NULL, NULL),
    (7, NULL, NULL);

INSERT INTO target SELECT * FROM source ORDER BY b ON CONFLICT DO NOTHING;

SELECT * FROM target;

INSERT INTO target SELECT 8, y, z FROM (VALUES (2, 2), (2, 3)) s(y, z)
ON CONFLICT (x) DO NOTHING;

SELECT * FROM target;

DROP TABLE source;

DROP TABLE target;

-- ------------------------------------------------------------------------------
-- Regression test for finishing UPSERT too early (#54456).
-- ------------------------------------------------------------------------------
CREATE TABLE t54456 (c INT PRIMARY KEY);
INSERT INTO t54456 SELECT i FROM generate_series(1, 25000) AS i ON CONFLICT (c) DO UPDATE SET c = excluded.c;

SELECT count(*) FROM t54456;

DROP TABLE t54456;

-- Regression test for #59125. Ensure that valid rows don't get filtered out
-- from ON CONFLICT DO NOTHING.
CREATE TABLE uniq (
  x TEXT PRIMARY KEY,
  y TEXT UNIQUE,
  z TEXT UNIQUE
);

INSERT INTO uniq VALUES ('x1', 'y1', 'z1');

-- The first row has a conflict due to the unique index on y, so it should be
-- discarded. The second row does not conflict with the existing row, so it
-- should be inserted. The third row is a duplicate of the second row, so it
-- should be discarded.
INSERT INTO uniq VALUES ('x2', 'y1', 'z2'), ('x2', 'y2', 'z2'), ('x2', 'y2', 'z2')
ON CONFLICT DO NOTHING;

SELECT * FROM uniq;

DROP TABLE uniq;

-- ------------------------------------------------------------------------------
-- Test explicitly specified arbiter indexes.
-- ------------------------------------------------------------------------------
CREATE TABLE arbiter_index (a INT, b INT, c INT, PRIMARY KEY (a, b), UNIQUE (c));

INSERT INTO arbiter_index VALUES (1,2,3)
ON CONFLICT ON CONSTRAINT arbiter_index_pkey DO NOTHING;

INSERT INTO arbiter_index VALUES(1,2,3)
ON CONFLICT ON CONSTRAINT arbiter_index_pkey DO NOTHING;

INSERT INTO arbiter_index VALUES(2,2,3)
ON CONFLICT ON CONSTRAINT arbiter_index_c_key DO UPDATE SET c=10;

SELECT * FROM arbiter_index;

DROP TABLE arbiter_index;

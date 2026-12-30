-- From https://github.com/cockroachdb/cockroach/blob/v23.2.15/pkg/sql/logictest/testdata/logic_test/select_index
-- Modified by the Tenax authors: only statements that PostgreSQL has, in PostgreSQL's syntax.
-- The Business Source License of the original (see COCKROACH-BSL.txt) changed to the Apache License 2.0 on 2026-10-01.

CREATE TABLE t (
  a INT PRIMARY KEY,
  b INT,
  c INT
);
CREATE INDEX b_desc ON t (b DESC);
CREATE INDEX bc ON t (b, c);

INSERT INTO t VALUES (1, 2, 3), (3, 4, 5), (5, 6, 7);

SELECT a FROM t WHERE a < 4.0;

SELECT b FROM t WHERE c > 4.0 AND a < 4;

DROP TABLE t;

CREATE TABLE ab (
  s TEXT,
  i INT
);
INSERT INTO ab VALUES ('a', 1), ('b', 1), ('c', 1);

SELECT i, s FROM ab WHERE (i, s) < (1, 'c');

CREATE INDEX baz ON ab (i, s);
SELECT i, s FROM ab WHERE (i, s) < (1, 'c');

DROP TABLE ab;

CREATE TABLE tab0(
  k INT PRIMARY KEY,
  a INT,
  b INT
);

SELECT k FROM tab0 WHERE (a IN (6) AND a > 6) OR b >= 4;

DROP TABLE tab0;

-- Regression tests for #12022

CREATE TABLE t12022 (
  c1 INT,
  c2 BOOL
);
CREATE UNIQUE INDEX i ON t12022 (c1, c2);

INSERT INTO t12022 VALUES
  (1, NULL), (1, false), (1, true),
  (2, NULL), (2, false), (2, true);

SELECT * FROM t12022 WHERE (c1, c2) > (1, NULL) ORDER BY (c1, c2);

SELECT * FROM t12022 WHERE (c1, c2) > (1, false) ORDER BY (c1, c2);

SELECT * FROM t12022 WHERE (c1, c2) > (1, true) ORDER BY (c1, c2);

SELECT * FROM t12022 WHERE (c1, c2) < (2, NULL) ORDER BY (c1, c2);

SELECT * FROM t12022 WHERE (c1, c2) < (2, false) ORDER BY (c1, c2);

SELECT * FROM t12022 WHERE (c1, c2) < (2, true) ORDER BY (c1, c2);

DROP TABLE t12022;

CREATE TABLE abcd (
  a INT,
  b INT,
  c INT,
  d INT
);
CREATE INDEX adb ON abcd (a, d, b);
CREATE INDEX abcd_abcd_idx ON abcd (a, b, c, d);

-- Regression tests for #20362 (IS NULL handling).
INSERT INTO abcd VALUES
(NULL, NULL, NULL),
(NULL, NULL, 1),
(NULL, NULL, 5),
(NULL, NULL, 10),
(NULL, 1,    NULL),
(NULL, 1,    1),
(NULL, 1,    5),
(NULL, 1,    10),
(NULL, 5,    NULL),
(NULL, 5,    1),
(NULL, 5,    5),
(NULL, 5,    10),
(NULL, 10,   NULL),
(NULL, 10,   1),
(NULL, 10,   5),
(NULL, 10,   10),
(1,    NULL, NULL),
(1,    NULL, 1),
(1,    NULL, 5),
(1,    NULL, 10),
(1,    1,    NULL),
(1,    1,    1),
(1,    1,    5),
(1,    1,    10),
(1,    5,    NULL),
(1,    5,    1),
(1,    5,    5),
(1,    5,    10),
(1,    10,   NULL),
(1,    10,   1),
(1,    10,   5),
(1,    10,   10);

SELECT * FROM abcd WHERE a IS NULL AND b > 5;

SELECT * FROM abcd WHERE a IS NULL AND b < 5;

SELECT * FROM abcd WHERE a IS NULL ORDER BY b, c;

SELECT * FROM abcd WHERE a = 1 AND b IS NULL AND c > 0 AND c < 10 ORDER BY c;

DROP TABLE abcd;

-- Regression test for #21831.
CREATE TABLE str (k INT PRIMARY KEY, v TEXT);
CREATE INDEX ON str (v);

INSERT INTO str VALUES (1, 'A'), (4, 'AB'), (2, 'ABC'), (5, 'ABCD'), (3, 'ABCDEZ'), (9, 'ABD'), (10, '\CBA'), (11, 'A%'), (12, 'CAB.*'), (13, 'CABD');

SELECT k, v FROM str WHERE v LIKE 'ABC%';

SELECT k, v FROM str WHERE v LIKE '\ABC%';

SELECT k, v FROM str WHERE v LIKE 'ABC\';

SELECT k, v FROM str WHERE v LIKE '\\CBA%';

SELECT k, v FROM str WHERE v LIKE 'A\%';

SELECT k, v FROM str WHERE v LIKE 'CAB.*';

SELECT k, v FROM str WHERE v LIKE 'ABC%Z';

SELECT k, v FROM str WHERE v LIKE '\ABCDE_';

SELECT k, v FROM str WHERE v SIMILAR TO 'ABC_*';

DROP TABLE str;

-- Regression tests for #22670.
CREATE TABLE xy (x INT, y INT);
CREATE INDEX ON xy (y);

CREATE INDEX xy_idx ON xy (x, y);

INSERT INTO xy VALUES (NULL, NULL), (1, NULL), (NULL, 1), (1, 1);

SELECT * FROM xy WHERE x IN (NULL, 1, 2);

CREATE TABLE ef (e INT, f INT);
CREATE INDEX ON ef (f);

INSERT INTO ef VALUES (NULL, 1), (1, 1);

SELECT e FROM ef WHERE f > 0 AND f < 2 ORDER BY f, e;

SELECT * FROM xy WHERE (x, y) IN ((NULL, NULL), (1, NULL), (NULL, 1), (1, 1), (1, 2));

DROP TABLE xy;
DROP TABLE ef;

-- Test index constraints for IS (NOT) TRUE/FALSE.
CREATE TABLE bool1 (
  a BOOL
);
CREATE INDEX ON bool1 (a);
INSERT INTO bool1 VALUES (NULL), (TRUE), (FALSE);

SELECT * FROM bool1 WHERE a IS NULL;

SELECT * FROM bool1 WHERE a IS NOT NULL;

SELECT * FROM bool1 WHERE a IS TRUE;

SELECT * FROM bool1 WHERE a IS NOT TRUE;

SELECT * FROM bool1 WHERE a IS FALSE;

SELECT * FROM bool1 WHERE a IS NOT FALSE;

DROP TABLE bool1;

CREATE TABLE bool2 (
  a BOOL NOT NULL
);
CREATE INDEX ON bool2 (a);
INSERT INTO bool2 VALUES (TRUE), (FALSE);

SELECT * FROM bool2 WHERE a IS NULL;

SELECT * FROM bool2 WHERE a IS NOT NULL;

SELECT * FROM bool2 WHERE a IS TRUE;

SELECT * FROM bool2 WHERE a IS NOT TRUE;

SELECT * FROM bool2 WHERE a IS FALSE;

SELECT * FROM bool2 WHERE a IS NOT FALSE;

DROP TABLE bool2;

-- Test index constraints for IS (NOT) DISTINCT FROM on an integer column.
CREATE TABLE int (
  a INT
);
CREATE INDEX ON int (a);
INSERT INTO int VALUES (NULL), (0), (1), (2);

SELECT * FROM int WHERE a IS NOT DISTINCT FROM 2;

SELECT * FROM int WHERE a IS DISTINCT FROM 2;

DROP TABLE int;

-- ------------------------------------------------------------------------------
-- Non-covering index
-- ------------------------------------------------------------------------------
CREATE TABLE noncover (
  a INT PRIMARY KEY,
  b INT,
  c INT,
  d INT
);
CREATE INDEX b ON noncover (b);
CREATE UNIQUE INDEX c ON noncover (c);

INSERT INTO noncover VALUES (1, 2, 3, 4), (5, 6, 7, 8);

SELECT * FROM noncover WHERE b = 2;

-- Subset of output columns, not including tested column.
SELECT a, d FROM noncover WHERE b=2;

-- Subset of output columns, not including tested column or order by column.
SELECT a FROM noncover WHERE b=2 ORDER BY c DESC;

-- Projecting a non-covered column in a sorted result.
SELECT a, b, d FROM noncover WHERE b=2 ORDER BY b;

-- Using a non-covered column in a filtered and sorted result.
SELECT a, b FROM noncover WHERE b=2 AND d>3 ORDER BY b;

SELECT * FROM noncover WHERE c = 7;

SELECT * FROM noncover WHERE c > 0 ORDER BY c DESC;

SELECT * FROM noncover WHERE c > 0 AND d = 8;

-- Contradiction
SELECT * FROM noncover WHERE b = 5 AND b <> 5;

-- Contradiction with remainder filter
SELECT * FROM noncover WHERE b = 5 AND b <> 5 AND d>100;

DROP TABLE noncover;

-- ------------------------------------------------------------------------------
-- These tests verify that filters on index columns are evaluated in the index
-- before looking up rows in the table.
-- ------------------------------------------------------------------------------
CREATE TABLE t2 (
  a INT PRIMARY KEY,
  b INT,
  c INT,
  s TEXT
);
CREATE INDEX bc ON t2 (b, c);

INSERT INTO t2 VALUES
  (1, 1, 1, '11'),
  (2, 1, 2, '12'),
  (3, 1, 3, '13'),
  (4, 2, 1, '21'),
  (5, 2, 2, '22'),
  (6, 2, 3, '23'),
  (7, 3, 1, '31'),
  (8, 3, 2, '32'),
  (9, 3, 3, '33');

SELECT a FROM t2 WHERE b = 2 OR ((b BETWEEN 2 AND 1) AND ((s != 'a') OR (s = 'a')));

DROP TABLE t2;

CREATE TABLE t3 (k INT PRIMARY KEY, v INT, w INT);
CREATE INDEX v ON t3 (v);

INSERT INTO t3 VALUES
  (10, 50, 1),
  (30, 40, 2),
  (50, 30, 3),
  (70, 20, 4),
  (90, 10, 5),
  (110, 0, 6),
  (130, -10, 7);

SELECT w FROM t3 WHERE v > 0 AND v < 100 ORDER BY v;

DROP TABLE t3;

CREATE TABLE tab1 (
      pk INTEGER NOT NULL,
      col0 INTEGER NULL,
      col1 FLOAT NULL,
      col2 TEXT NULL,
      col3 INTEGER NULL,
      col4 FLOAT NULL,
      col5 TEXT NULL,
      CONSTRAINT "primary" PRIMARY KEY (pk)
);
CREATE INDEX idx_tab1_0 ON tab1 (col0 ASC);
CREATE INDEX idx_tab1_1 ON tab1 (col1 ASC);
CREATE INDEX idx_tab1_3 ON tab1 (col3 ASC);
CREATE INDEX idx_tab1_4 ON tab1 (col4 ASC);

INSERT INTO tab1(pk, col0, col3) VALUES
  (1, 65, 65),
  (2, 87, 87),
  (3, 70, 70),
  (4, 88, 88),
  (5, 69, 69),
  (6, 72, 72),
  (7, 82, 82);

SELECT pk, col0 FROM tab1 WHERE (col3 BETWEEN 66 AND 87) ORDER BY 1 DESC;

DROP TABLE tab1;

-- Use a unique index with a nullable column. Ensure that when the index is used,
-- it returns all rows.
CREATE TABLE abc (a INT, b INT, c INT, PRIMARY KEY(a, b));
CREATE UNIQUE INDEX c ON abc (c);

INSERT INTO abc (a, b, c) VALUES (0, 1, NULL);
INSERT INTO abc (a, b, c) VALUES (0, 2, NULL);
INSERT INTO abc (a, b, c) VALUES (1, 1, NULL);
INSERT INTO abc (a, b, c) VALUES (1, 2, NULL);
INSERT INTO abc (a, b, c) VALUES (2, 1, 1);
INSERT INTO abc (a, b, c) VALUES (2, 2, 2);

SELECT * FROM abc WHERE (c IS NULL OR c=2) AND a>0;

DROP TABLE abc;

-- Regression test for #38878 (OR and exclusive string boundaries).
CREATE TABLE t38878 (k1 TEXT, k2 TEXT, v INT, PRIMARY KEY (k1, k2));

INSERT INTO t38878 VALUES ('a', 'u', 1), ('b', 'v', 2), ('c', 'w', 3), ('d', 'x', 4), ('d', 'x2', 5);

SELECT * FROM t38878 WHERE k1 = 'b' OR (k1 > 'b' AND k1 < 'd');

SELECT * FROM t38878 WHERE (k1 = 'd' AND k2 = 'x') OR k1 = 'b' OR (k1 > 'b' AND k1 < 'd');

DROP TABLE t38878;

-- Regression test for #47976 (many ORs).
CREATE TABLE t47976 (
  k INT PRIMARY KEY,
  a INT,
  b FLOAT,
  c INT
);
CREATE INDEX ON t47976 (a);
CREATE INDEX ON t47976 (b);
CREATE INDEX ON t47976 (c);

SELECT k FROM t47976 WHERE
  (a >= 6 OR b < 8 OR c IN (23, 27, 53)) AND
  (a = 1 OR b >= 12 OR c IS NULL) AND
  (a < 1 OR b = 6.8 OR c = 12) AND
  (a > 4 OR b <= 5.23 OR c IN (1, 2, 3)) AND
  (a = 12 OR b = 15.23 OR c = 14) AND
  (a > 58 OR b < 0 OR c >= 13);

DROP TABLE t47976;

-- Regression test for incorrectly splitting a lookup row with NULL values not in the lookup key (#76289).
CREATE TABLE t76289_1 (
  pk1 DECIMAL NOT NULL, pk2 INT8 NOT NULL, c1 INT8, c2 INT8,
  PRIMARY KEY (pk1, pk2),
  UNIQUE (pk2)
);
INSERT INTO t76289_1 (pk1, pk2, c1) VALUES (1::DECIMAL, 0::INT8, 0::INT8);

SELECT c2 FROM t76289_1 WHERE pk2 = 0;

DROP TABLE t76289_1;

CREATE TABLE t76289_2 (
  pk1 DECIMAL NOT NULL, pk2 INT8 NOT NULL, c1 INT8, c2 INT8,
  PRIMARY KEY (pk1, pk2)
);
CREATE INDEX ON t76289_2 (pk2);
INSERT INTO t76289_2 (pk1, pk2, c1) VALUES (1::DECIMAL, 0::INT8, 0::INT8);

SELECT c2 FROM t76289_2 WHERE pk2 = 0;

DROP TABLE t76289_2;

-- Regression test for scanning a row with NULL values from a secondary index (#88110).
CREATE TABLE t88110 (
  _i INT8 NOT NULL, _bool BOOL, _int INT8,
  UNIQUE (_bool) INCLUDE(_int)
);
INSERT INTO t88110 (_i, _bool, _int) VALUES (0, false, NULL);

SELECT DISTINCT _int FROM t88110 WHERE NOT _bool;

DROP TABLE t88110;

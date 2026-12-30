-- From https://github.com/cockroachdb/cockroach/blob/v23.2.15/pkg/sql/logictest/testdata/logic_test/order_by
-- Modified by the Tenax authors: only statements that PostgreSQL has, in PostgreSQL's syntax.
-- The Business Source License of the original (see COCKROACH-BSL.txt) changed to the Apache License 2.0 on 2026-10-01.

CREATE TABLE t (
  a INT PRIMARY KEY,
  b INT,
  c BOOLEAN
);

INSERT INTO t VALUES (1, 9, true), (2, 8, false), (3, 7, NULL);

SELECT c FROM t ORDER BY c;

SELECT c FROM t ORDER BY c DESC;

SELECT a, b FROM t ORDER BY b;

SELECT a, b FROM t ORDER BY b DESC;

SELECT a FROM t ORDER BY 1 DESC;

SELECT a, b FROM t ORDER BY b DESC LIMIT 2;

SELECT DISTINCT c, b FROM t ORDER BY b DESC LIMIT 2;

SELECT a AS foo, b FROM t ORDER BY foo DESC;

-- Check that ambiguous references to renders are properly reported.
SELECT a AS foo, b AS foo FROM t ORDER BY foo;

-- Check that no ambiguity is reported if the ORDER BY name refers
-- to two or more equivalent renders (special case in SQL92).
SELECT a AS foo, (a) AS foo FROM t ORDER BY foo LIMIT 1;

SELECT a AS "foo.bar", b FROM t ORDER BY "foo.bar" DESC;

SELECT a AS foo, b FROM t ORDER BY a DESC;

SELECT b FROM t ORDER BY a DESC;

INSERT INTO t VALUES (4, 7), (5, 7);

SELECT a, b FROM t WHERE b = 7 ORDER BY b, a;

SELECT a, b FROM t ORDER BY b, a DESC;

SELECT a, b, a+b AS ab FROM t WHERE b = 7 ORDER BY ab DESC, a;

SELECT a FROM t ORDER BY a+b DESC, a;

SELECT a FROM t ORDER BY (((a)));

(((SELECT a FROM t))) ORDER BY a DESC LIMIT 4;

(((SELECT a FROM t ORDER BY a DESC LIMIT 4)));

((SELECT a FROM t ORDER BY a)) ORDER BY a;

SELECT CASE a WHEN 1 THEN b ELSE c END as val FROM t ORDER BY val;

SELECT * FROM t ORDER BY 0;

SELECT * FROM t ORDER BY true;

SELECT * FROM t ORDER BY 'a';

SELECT * FROM t ORDER BY 2.5;

SELECT * FROM t ORDER BY foo;

SELECT a FROM t ORDER BY a.b;

DROP TABLE t;

CREATE TABLE abc (
  a INT,
  b INT,
  c INT,
  d VARCHAR,
  PRIMARY KEY (a, b, c)
);
CREATE UNIQUE INDEX bc ON abc (b, c);
CREATE INDEX ba ON abc (b, a);

INSERT INTO abc VALUES (1, 2, 3, 'one'), (4, 5, 6, 'Two');

SELECT d FROM abc ORDER BY lower(d);

SELECT a FROM abc ORDER BY a DESC;

SELECT a FROM abc ORDER BY a DESC LIMIT 1;

SELECT a FROM abc ORDER BY a DESC OFFSET 1;

DROP TABLE abc;

CREATE TABLE bar (id INT PRIMARY KEY, baz TEXT);
CREATE UNIQUE INDEX i_bar ON bar (baz);

INSERT INTO bar VALUES (0, NULL), (1, NULL);

SELECT * FROM bar ORDER BY baz, id;

DROP TABLE bar;

CREATE TABLE abcd (
  a INT PRIMARY KEY,
  b INT,
  c INT,
  d INT
);
CREATE INDEX abc ON abcd (a, b, c);

INSERT INTO abcd VALUES (1, 4, 2, 3), (2, 3, 4, 1), (3, 2, 1, 2), (4, 4, 1, 1);

SELECT a+b FROM (SELECT * FROM abcd ORDER BY d);

SELECT b+d FROM (SELECT * FROM abcd ORDER BY a,d);

DROP TABLE abcd;

CREATE TABLE nan (id INT PRIMARY KEY, x REAL);

INSERT INTO nan VALUES (1, 'NaN'), (2, -1), (3, 1), (4, 'NaN');

SELECT x FROM nan ORDER BY x;

DROP TABLE nan;

-- Test ORDER BY with STORING column.
CREATE TABLE store (
    id INT PRIMARY KEY,
    baz TEXT,
    extra INT
);
CREATE UNIQUE INDEX i_store ON store (baz) INCLUDE (extra);

INSERT INTO store VALUES (0, NULL, 10), (1, NULL, 5);

-- A unique index still allows duplicate NULL values.
SELECT * FROM store ORDER BY baz, extra;

DROP TABLE store;

-- ORDER BY INDEX and ORDER BY PRIMARY KEY of the original, with their columns written out.
CREATE TABLE kv(k INT PRIMARY KEY, v INT);
CREATE INDEX foo ON kv(v DESC);

INSERT INTO kv VALUES (1, 1), (2, 1), (3, 1), (4, 1), (5, 1);

SELECT k FROM kv ORDER BY v DESC, k;

DROP TABLE kv;

CREATE TABLE abc2 (
  a INT,
  b INT,
  c INT,
  PRIMARY KEY (a, b)
);
CREATE UNIQUE INDEX bc ON abc2 (b, c);
CREATE INDEX ba ON abc2 (b, a);

INSERT INTO abc2 VALUES (2, 30, 400), (1, 30, 500), (3, 30, 300);

SELECT a, b, c FROM abc2 ORDER BY a, b;

SELECT a, b, c FROM abc2 ORDER BY a DESC, b DESC;

SELECT a, b, c FROM abc2 ORDER BY b, c;

SELECT a, b, c FROM abc2 ORDER BY b DESC, c DESC;

SELECT a, b, c FROM abc2 ORDER BY b, a;

SELECT a, b, c FROM abc2 ORDER BY b DESC, a DESC;

DROP TABLE abc2;

-- NULLS FIRST, NULLS LAST test cases.

CREATE TABLE xy(x INT, y INT);

INSERT INTO xy VALUES (2, NULL), (NULL, 6), (2, 5), (4, 8);

SELECT x, y FROM xy ORDER BY y NULLS FIRST;

SELECT x, y FROM xy ORDER BY y NULLS LAST;

SELECT x, y FROM xy ORDER BY y DESC NULLS FIRST;

SELECT x, y FROM xy ORDER BY y DESC NULLS LAST;

CREATE INDEX y_idx ON xy(y);

SELECT x, y FROM xy ORDER BY y NULLS LAST;

INSERT INTO xy VALUES (NULL, NULL);

SELECT x, y FROM xy ORDER BY x NULLS FIRST, y NULLS LAST;

SELECT x, y FROM xy ORDER BY x NULLS LAST, y DESC NULLS FIRST;

DROP TABLE xy;

-- Regression test for #106678.
CREATE TABLE t106678 (a INT, b INT);
INSERT INTO t106678 VALUES (2, 0), (1, 100), (2, 0), (3, 20), (1, -1);

-- The results should be ordered by (a, b), not just by (a).
SELECT a, b FROM (SELECT a, b FROM t106678 ORDER BY a LIMIT 3) ORDER BY a, b;

-- Should return the (1, -1) row, not the (1, 100) row.
SELECT a, b FROM (SELECT a, b FROM t106678 ORDER BY a LIMIT 3) ORDER BY a, b LIMIT 1;

DROP TABLE t106678;

-- From https://github.com/cockroachdb/cockroach/blob/v23.2.15/pkg/sql/logictest/testdata/logic_test/union
-- The Business Source License of the original (see COCKROACH-BSL.txt) changed to the Apache License 2.0 on 2026-10-01.
-- Changed by the Tenax authors: only the statements are kept, in PostgreSQL's syntax.
VALUES (1), (1), (1), (2), (2) UNION VALUES (1), (3), (1);
VALUES (1), (1), (1), (2), (2) UNION ALL VALUES (1), (3), (1);
VALUES (1), (1), (1), (2), (2) INTERSECT VALUES (1), (3), (1);
VALUES (1), (1), (1), (2), (2) INTERSECT ALL VALUES (1), (3), (1);
VALUES (1), (1), (1), (2), (2) EXCEPT VALUES (1), (3), (1);
VALUES (1), (1), (1), (2), (2) EXCEPT ALL VALUES (1), (3), (1);
VALUES (1, 2), (1, 1), (1, 2), (2, 1), (2, 1) UNION VALUES (1, 3), (3, 4), (1, 1);
VALUES (1), (1), (1), (2), (2) UNION ALL VALUES (1), (3), (1) ORDER BY 1 DESC LIMIT 2;
VALUES (1) UNION ALL VALUES (NULL) ORDER BY 1;
VALUES (NULL) UNION ALL VALUES (1) ORDER BY 1;
VALUES (NULL) UNION ALL VALUES (NULL);
SELECT x, pg_typeof(y) FROM (SELECT 1, NULL UNION ALL SELECT 2, 4) AS t(x, y);
SELECT x, pg_typeof(y) FROM (SELECT 1, 3 UNION ALL SELECT 2, NULL) AS t(x, y);
VALUES (1) INTERSECT VALUES (NULL) ORDER BY 1;
VALUES (NULL) INTERSECT VALUES (1) ORDER BY 1;
VALUES (NULL) INTERSECT VALUES (NULL);
VALUES (1) EXCEPT VALUES (NULL) ORDER BY 1;
VALUES (NULL) EXCEPT VALUES (1) ORDER BY 1;
VALUES (NULL) EXCEPT VALUES (NULL);
CREATE TABLE uniontest (
  k int8,
  v int8
);
INSERT INTO uniontest VALUES
(1, 1),
(1, 1),
(1, 1),
(1, 2),
(1, 2),
(2, 1),
(2, 3),
(2, 1);
SELECT v FROM uniontest WHERE k = 1 UNION SELECT v FROM uniontest WHERE k = 2;
SELECT v FROM uniontest WHERE k = 1 UNION ALL SELECT v FROM uniontest WHERE k = 2;
SELECT v FROM uniontest WHERE k = 1 INTERSECT SELECT v FROM uniontest WHERE k = 2;
SELECT v FROM uniontest WHERE k = 1 INTERSECT ALL SELECT v FROM uniontest WHERE k = 2;
SELECT v FROM uniontest WHERE k = 1 EXCEPT SELECT v FROM uniontest WHERE k = 2;
SELECT v FROM uniontest WHERE k = 1 EXCEPT ALL SELECT v FROM uniontest WHERE k = 2;
(SELECT v FROM uniontest WHERE k = 1 UNION ALL SELECT v FROM uniontest WHERE k = 2) ORDER BY 1 DESC LIMIT 2;
SELECT v FROM uniontest WHERE k = 1 UNION ALL SELECT v FROM uniontest WHERE k = 2 ORDER BY 1 DESC LIMIT 2;
SELECT * FROM (SELECT * FROM (VALUES (1)) a LEFT JOIN (VALUES (1) UNION VALUES (2)) b on a.column1 = b.column1);
SELECT * FROM (VALUES (1)) a LEFT JOIN (VALUES (1) UNION VALUES (2)) b on a.column1 = b.column1;
SELECT 1, 2 UNION SELECT 3;
SELECT 1, 2 INTERSECT SELECT 3;
SELECT 1, 2 EXCEPT SELECT 3;
SELECT 1 UNION SELECT 3 ORDER BY z;
CREATE TABLE a (a int8 PRIMARY KEY);
CREATE TABLE b (a int8 PRIMARY KEY);
SELECT * FROM a UNION ALL SELECT * FROM b;
CREATE TABLE c (a int8 PRIMARY KEY, b int8);
SELECT a FROM a WHERE a > 2 UNION ALL (SELECT a FROM c WHERE b > 2) ORDER BY 1 LIMIT 1;
select *,1 from (values(1,2) union all select 2,2 from c);
INSERT INTO a VALUES (1);
INSERT INTO c VALUES (1,2);
INSERT INTO c VALUES (3,4);
SELECT a FROM (SELECT a FROM a UNION ALL SELECT a FROM c) ORDER BY a;
SELECT a FROM (SELECT a FROM a WHERE a > 3 AND a < 1 UNION ALL SELECT a FROM c) ORDER BY a;
SELECT a FROM (SELECT a FROM c UNION ALL SELECT a FROM a WHERE a > 3 AND a < 1) ORDER BY a;
SELECT a FROM (SELECT a FROM c UNION ALL SELECT a FROM a) WHERE a > 0 AND a < 3;
SELECT 1 FROM (SELECT a FROM a WHERE a > 3 UNION ALL SELECT a FROM c);
SELECT * from ((values (1.0::decimal)) EXCEPT (values (1.00::decimal))) WHERE column1::text != '1.00';
CREATE TABLE tab41973 ();
SELECT 1 FROM ((SELECT * FROM tab41973) UNION ALL (SELECT * FROM tab41973));
CREATE TABLE ab (a INT4, b INT8);
INSERT INTO ab VALUES (1, 1), (1, 2), (2, 1), (2, 2);
SELECT a FROM ab UNION SELECT b FROM ab;
SELECT b FROM ab UNION SELECT a FROM ab;
DROP TABLE ab;
CREATE TABLE t59611 (a int8);
INSERT INTO t59611 VALUES (1);
WITH
  cte (cte_col)
    AS (
      SELECT
        *
      FROM
        (VALUES ((SELECT NULL FROM t59611 ORDER BY 1 LIMIT 1)))
      UNION SELECT * FROM (VALUES ((1, 2)))
    )
SELECT
  NULL
FROM
  cte;
CREATE TABLE t34524 (a int8 PRIMARY KEY);
(SELECT NULL FROM t34524) EXCEPT (VALUES((SELECT 1 FROM t34524 ORDER BY 1 LIMIT 1)), (1));
CREATE TABLE ab (a int8 PRIMARY KEY, b int8);
CREATE INDEX ON ab (b, a);
INSERT INTO ab VALUES
  (1, 1),
  (2, 2),
  (3, 1),
  (4, 2),
  (5, 1),
  (6, 2),
  (7, 3);
CREATE TABLE xy (x int8 PRIMARY KEY, y int8);
CREATE INDEX ON xy (y, x);
INSERT INTO xy VALUES
  (1, 1),
  (2, 3),
  (3, 2),
  (4, 3),
  (5, 1),
  (6, 3);
SELECT a, b FROM ab UNION SELECT x AS a, y AS b FROM xy ORDER BY b, a;
SELECT a FROM ab UNION ALL SELECT x AS a FROM xy ORDER BY a;
SELECT a, b FROM ab INTERSECT SELECT x AS a, y AS b FROM xy ORDER BY b, a;
SELECT b FROM ab INTERSECT ALL SELECT y AS b FROM xy ORDER BY b;
SELECT b, a FROM ab EXCEPT SELECT y AS b, x AS a FROM xy ORDER BY b, a;
SELECT b FROM ab EXCEPT ALL SELECT y AS b FROM xy ORDER BY b;
SELECT a, b FROM ab UNION SELECT x AS a, y AS b FROM xy;
SELECT a, b FROM ab INTERSECT SELECT x AS a, y AS b FROM xy;
SELECT b FROM ab INTERSECT ALL SELECT y AS b FROM xy;
SELECT b, a FROM ab EXCEPT SELECT y AS b, x AS a FROM xy;
SELECT b FROM ab EXCEPT ALL SELECT y AS b FROM xy;
SELECT a FROM ab UNION ALL SELECT x AS a FROM xy;
TRUNCATE ab;
TRUNCATE xy;
INSERT INTO ab VALUES (1, 1), (2, 2), (3, 3), (4, 4), (5, 5);
INSERT INTO xy VALUES (1, 1), (3, 3), (5, 5), (7, 7);
SELECT a, b FROM ab UNION SELECT x, y FROM xy ORDER BY a;
SELECT a, b FROM ab UNION ALL SELECT x, y FROM xy ORDER BY a;
SELECT a, b FROM ab INTERSECT SELECT x, y FROM xy ORDER BY a;
SELECT a, b FROM ab INTERSECT ALL SELECT x, y FROM xy ORDER BY a;
SELECT a, b FROM ab EXCEPT SELECT x, y FROM xy ORDER BY a;
SELECT a, b FROM ab EXCEPT ALL SELECT x, y FROM xy ORDER BY a;
WITH q (x, y) AS (
  SELECT * FROM (VALUES ('a', 'a'), ('b', 'b'), ('c', 'c'))
  UNION ALL
  SELECT * FROM (VALUES ('d', 'd'))
)
SELECT 'e', y FROM q
ORDER BY x;
CREATE TABLE abc (a int8, b int8, c int8);
CREATE INDEX ON abc (a, b, c DESC);
INSERT INTO abc VALUES (1, 1, 1), (1, 2, 2), (1, 2, 3), (2, 2, 2), (2, 2, 3);
CREATE TABLE def (d int8 PRIMARY KEY, e int8, f int8);
INSERT INTO def VALUES (1, 1, 1), (2, 2, 2), (3, 2, 3), (4, 2, 2), (5, 2, 3);
SELECT d, e, f FROM def EXCEPT SELECT a, b, c FROM abc ORDER by d, e;
CREATE TABLE abcd (a int8, b int8, c int8, d int8);
CREATE INDEX ON abcd (a, b, c DESC) INCLUDE (d);
INSERT INTO abcd VALUES (1, 1, 1, 1), (1, 2, 2, 2), (1, 2, 3, 3), (2, 2, 2, 2), (2, 2, 3, 3);
CREATE TABLE efgh (e int8 PRIMARY KEY, f int8, g int8, h int8);
INSERT INTO efgh VALUES (1, 1, 1, 1), (2, 2, 2, 2), (3, 2, 3, 3), (4, 2, 2, 2), (5, 2, 3, 3);
SELECT e, f, g, h FROM efgh EXCEPT SELECT a, b, c, d FROM abcd ORDER by e, f;
SELECT a, b AS b1, b AS b2 FROM abc EXCEPT SELECT a, b, c FROM abc ORDER by a, b1;
SELECT a, b AS b1, b AS b2 FROM abc INTERSECT SELECT a, c, b FROM abc ORDER by a, b2;
DROP TABLE uniontest;
DROP TABLE a;
DROP TABLE b;
DROP TABLE c;
DROP TABLE tab41973;
DROP TABLE t59611;
DROP TABLE t34524;
DROP TABLE ab;
DROP TABLE xy;
DROP TABLE abc;
DROP TABLE def;
DROP TABLE abcd;
DROP TABLE efgh;

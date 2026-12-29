-- From https://github.com/cockroachdb/cockroach/blob/v23.2.15/pkg/sql/logictest/testdata/logic_test/lookup_join
-- The Business Source License of the original (see COCKROACH-BSL.txt) changed to the Apache License 2.0 on 2026-10-01.
-- Changed by the Tenax authors: only the statements are kept, in PostgreSQL's syntax.
CREATE TABLE abc (a int8, b int8, c int8, PRIMARY KEY (a, c));
INSERT INTO abc VALUES (1, 1, 2), (2, 1, 1), (2, NULL, 2);
CREATE TABLE def (d int8, e int8, f int8, PRIMARY KEY (f, e));
INSERT INTO def VALUES (1, 1, 2), (2, 1, 1), (NULL, 2, 1);
CREATE TABLE def_e_desc (d int8, e int8, f int8, PRIMARY KEY (f, e));
INSERT INTO def_e_desc VALUES (1, 1, 2), (2, 1, 1), (NULL, 2, 1);
CREATE TABLE def_e_decimal (d int8, e DECIMAL, f int8, PRIMARY KEY (f, e));
INSERT INTO def_e_decimal VALUES (1, 1, 2), (2, 1, 1), (NULL, 2, 1);
CREATE TABLE float_xy (x FLOAT, y int8);
CREATE INDEX ON float_xy (x, y);
CREATE INDEX ON float_xy (x DESC, y);
INSERT INTO float_xy VALUES (1, 1), (2, 1), (NULL, 2), ('NaN'::FLOAT, 3), ('+Inf'::FLOAT, 4), ('-Inf'::FLOAT, 5);
CREATE TABLE string_xy (x TEXT, y int8);
CREATE INDEX ON string_xy (x, y);
CREATE INDEX ON string_xy (x DESC, y);
INSERT INTO string_xy VALUES ('abc', 1), ('abcd', 2), ('bcd', 3), ('xyz', 4), ('', 5), (NULL, 6);
CREATE TABLE time_xy (x TIME, y TIMESTAMP);
CREATE INDEX x_idx ON time_xy (x);
CREATE INDEX y_idx ON time_xy (y);
INSERT INTO time_xy
VALUES
('00:00:00'::TIME, '2016-06-22 19:10:25'::TIMESTAMP),
('24:00:00'::TIME, '2042-01-01 00:00:00'::TIMESTAMP),
('24:00:00'::TIME, '1970-01-01 00:00:00'::TIMESTAMP),
('00:52:12.19515'::TIME, NULL),
(NULL, 'infinity'::TIMESTAMP),
('00:00:00'::TIME, '-infinity'::TIMESTAMP);
CREATE TABLE gh (g int8, h int8);
CREATE INDEX g_idx ON gh (g);
INSERT INTO gh VALUES (NULL, 1);
SELECT * FROM abc JOIN def ON f = b;
SELECT * FROM abc JOIN def ON f = b AND e = c;
SELECT * FROM abc JOIN def ON f = b WHERE a > 1 AND e > 1;
SELECT * FROM abc JOIN def ON f = b AND a > 1 AND e > 1;
SELECT * FROM abc JOIN def_e_desc ON f = b AND a > 1 AND e > 1;
SELECT * FROM abc JOIN def_e_decimal ON f = b AND a > 1 AND e > 1;
SELECT * FROM abc JOIN def ON f = b AND a > 1 AND e < -9223372036854775808;
SELECT * FROM abc JOIN def ON f = b AND a > 1 AND e > 9223372036854775807;
SELECT * FROM abc JOIN def_e_desc ON f = b AND a > 1 AND e < -9223372036854775808;
SELECT * FROM abc JOIN def_e_desc ON f = b AND a > 1 AND e > 9223372036854775807;
SELECT * FROM abc JOIN def ON f = a WHERE f > 1;
SELECT * FROM abc JOIN def ON f = b WHERE a >= e;
SELECT * FROM abc JOIN def_e_desc ON f = b WHERE a >= e;
SELECT * FROM abc JOIN def_e_decimal ON f = b WHERE a >= e;
SELECT * FROM abc JOIN def ON f = b AND a >= e;
SELECT * FROM abc JOIN def_e_desc ON f = b AND a >= e;
SELECT * FROM abc JOIN def_e_decimal ON f = b AND a >= e;
SELECT a, b, e FROM abc JOIN def ON f = b WHERE a >= e;
SELECT h FROM abc JOIN gh ON b = g;
CREATE TABLE data (a int8, b int8, c int8, d int8, PRIMARY KEY (a, b, c, d));
INSERT INTO data SELECT a, b, c, d FROM
   generate_series(1, 10) AS a(a),
   generate_series(1, 10) AS b(b),
   generate_series(1, 10) AS c(c),
   generate_series(1, 10) AS d(d);
SELECT count(*)
FROM (SELECT * FROM data WHERE c = 1) AS l
NATURAL JOIN (SELECT * FROM data WHERE c > 0) AS r;
CREATE TABLE foo (a int8, b int8);
INSERT INTO foo VALUES (0, 1), (0, 2), (1, 1);
CREATE TABLE bar (a int8 PRIMARY KEY, c int8);
INSERT INTO bar VALUES (0, 1), (1, 2), (2, 1);
SELECT * FROM foo NATURAL JOIN bar;
CREATE TABLE books (title TEXT, edition int8, shelf int8, PRIMARY KEY (title, edition));
INSERT INTO books VALUES
  ('SICP', 1, 2),
  ('Intro to Algo', 1, 1),
  ('Intro to Algo', 2, 1),
  ('Intro to Algo', 3, 2),
  ('Art of Computer Programming', 1, 2),
  ('Art of Computer Programming', 2, 2);
CREATE TABLE books2 (title TEXT, edition int8, shelf int8, PRIMARY KEY (title, edition));
INSERT INTO books2 VALUES
  ('SICP', 1, 2),
  ('Intro to Algo', 1, 1),
  ('Intro to Algo', 2, 1),
  ('Intro to Algo', 3, 2),
  ('Art of Computer Programming', 1, 2),
  ('Art of Computer Programming', 2, 2);
CREATE TABLE authors (name TEXT, book TEXT);
INSERT INTO authors VALUES
  ('Hal Abelson', 'SICP'),
  ('Geral Jay Sussman', 'SICP'),
  ('Thomas H Cormen', 'Intro to Algo'),
  ('Charles E Leiserson', 'Intro to Algo'),
  ('Ronald Rivest', 'Intro to Algo'),
  ('Clifford Stein', 'Intro to Algo'),
  ('Donald Knuth', 'Art of Computer Programming');
SELECT DISTINCT b1.title FROM books as b1 JOIN books2 as b2 ON b1.title = b2.title WHERE b1.shelf <> b2.shelf;
SELECT DISTINCT authors.name FROM books AS b1, books2 as b2, authors WHERE b1.title = b2.title AND authors.book = b1.title AND b1.shelf <> b2.shelf;
SELECT a.name FROM authors AS a JOIN books2 AS b2 ON a.book = b2.title ORDER BY a.name;
CREATE TABLE small (a int8 PRIMARY KEY, b int8, c int8, d int8);
CREATE TABLE large (a int8, b int8, c int8, d int8, PRIMARY KEY (a, b));
CREATE INDEX bc ON large (b) INCLUDE (c);
INSERT INTO small SELECT x, 2*x, 3*x, 4*x FROM
  generate_series(1, 10) AS a(x);
INSERT INTO large SELECT x, 2*x, 3*x, 4*x FROM
  generate_series(1, 10) AS a(x);
SELECT small.a, large.c FROM small JOIN large ON small.a = large.b;
SELECT small.a, large.d FROM small JOIN large ON small.a = large.b;
SELECT small.b, large.a FROM small LEFT JOIN large ON small.b = large.a;
SELECT t1.a, t2.b FROM small t1 LEFT JOIN large t2 ON t1.a = t2.a AND t2.b % 6 = 0 ORDER BY t1.a;
SELECT small.c, large.c FROM small LEFT JOIN large ON small.c = large.b;
SELECT small.c, large.d FROM small LEFT JOIN large ON small.c = large.b;
SELECT small.c, large.c FROM small LEFT JOIN large ON small.c = large.b AND large.c < 20;
SELECT small.c, large.d FROM small LEFT JOIN large ON small.c = large.b AND large.d < 30;
SELECT small.c FROM small WHERE EXISTS(SELECT 1 FROM large WHERE small.c = large.b AND large.d < 30);
SELECT small.c FROM small WHERE NOT EXISTS(SELECT 1 FROM large WHERE small.c = large.b AND large.d < 30);
CREATE TABLE t (a int8, b int8, c int8, d int8, e int8);
CREATE TABLE u (a int8, b int8, c int8, d int8, e int8, PRIMARY KEY (a, b, c));
INSERT INTO t VALUES
  (1, 2, 3, 4, 5);
INSERT INTO u VALUES
  (1, 2, 3, 4, 5),
  (2, 3, 4, 5, 6),
  (3, 4, 5, 6, 7);
CREATE INDEX idx ON u (d);
SELECT u.a FROM t JOIN u ON t.d = u.d AND t.a = u.a WHERE t.e = 5;
DROP INDEX idx;
CREATE UNIQUE INDEX idx ON u (d);
SELECT u.a FROM t JOIN u ON t.d = u.d AND t.a = u.a WHERE t.e = 5;
DROP INDEX idx CASCADE;
CREATE INDEX idx ON u (d, a);
SELECT u.a FROM t JOIN u ON t.d = u.d AND t.a = u.a AND t.b = u.b WHERE t.e = 5;
DROP INDEX idx;
CREATE INDEX idx ON u (d, b);
SELECT u.a FROM t JOIN u ON t.d = u.d AND t.a = u.a AND t.b = u.b WHERE t.e = 5;
DROP INDEX idx;
CREATE INDEX idx ON u (d, c);
SELECT u.a FROM t JOIN u ON t.d = u.d AND t.a = u.a AND t.d = u.d WHERE t.e = 5;
SELECT * FROM def JOIN abc ON a=f ORDER BY a;
SELECT * from abc WHERE EXISTS (SELECT * FROM def WHERE a=f);
SELECT * from abc WHERE NOT EXISTS (SELECT * FROM def WHERE a=f);
SELECT * from abc WHERE EXISTS (SELECT * FROM def WHERE a=f AND c=e);
SELECT * from abc WHERE NOT EXISTS (SELECT * FROM def WHERE a=f AND c=e);
SELECT * from abc WHERE EXISTS (SELECT * FROM def WHERE a=f AND d+b>1);
SELECT * from abc WHERE NOT EXISTS (SELECT * FROM def WHERE a=f AND d+b>1);
SELECT a,b from small WHERE EXISTS (SELECT a FROM data WHERE small.a=data.a) ORDER BY a;
SELECT a,b from small WHERE a+b<20 AND EXISTS (SELECT a FROM data WHERE small.a=data.a AND small.b+data.c>15) ORDER BY a;
CREATE TABLE tab4 (
  pk INT8 PRIMARY KEY, col0 INT8, col1 FLOAT8, col2 TEXT, col3 INT8, col4 FLOAT8, col5 TEXT,
  UNIQUE (col3, col4)
);
SELECT pk FROM tab4 WHERE col0 IN (SELECT col3 FROM tab4 WHERE col4 = 495.6) AND (col3 IS NULL);
CREATE TABLE t59615 (
  x int8 NOT NULL CHECK (x in (1, 3)),
  y int8 NOT NULL,
  z int8,
  PRIMARY KEY (x, y)
);
SELECT * FROM (VALUES (1), (2)) AS u(y) LEFT JOIN t59615 t ON u.y = t.y;
SELECT * FROM (VALUES (1), (2)) AS u(y) WHERE NOT EXISTS (
  SELECT * FROM t59615 t WHERE u.y = t.y
);
CREATE TABLE t78681 (
  x int8 NOT NULL CHECK (x in (1, 3)),
  y int8 NOT NULL,
  PRIMARY KEY (x, y)
);
INSERT INTO t78681 VALUES (1, 1), (3, 1);
SELECT * FROM (VALUES (1), (2)) AS u(y) WHERE EXISTS (
  SELECT * FROM t78681 t WHERE u.y = t.y
);
CREATE TABLE lookup_expr (
  r TEXT NOT NULL CHECK (r IN ('east', 'west')),
  v int8 NOT NULL,
  w int8,
  x int8,
  y int8 NOT NULL CHECK (y IN (10, 20)),
  z int8 NOT NULL CHECK (z = 5),
  PRIMARY KEY (r, v)
);
CREATE INDEX ON lookup_expr (r, x, y, z, w);
INSERT INTO lookup_expr VALUES
  ('east', 1, 1, 10, 10, 5),
  ('east', 2, NULL, 20, 10, 5),
  ('east', 3, 3, NULL, 10, 5),
  ('east', 4, 4, 40, 20, 5),
  ('east', 5, NULL, 50, 20, 5),
  ('west', 6, 1, 10, 20, 5),
  ('west', 7, NULL, NULL, 20, 5),
  ('west', 8, 2, 20, 20, 5),
  ('west', 9, 3, 30, 10, 5),
  ('west', 10, 4, 40, 10, 5);
SELECT * FROM (VALUES (1, 10), (2, 20), (3, NULL)) AS u(w, x) LEFT JOIN lookup_expr t
ON u.w = t.w AND u.x = t.x;
SELECT * FROM (VALUES (1, 10), (2, 20), (3, NULL)) AS u(w, x) WHERE NOT EXISTS (
  SELECT * FROM lookup_expr t WHERE u.w = t.w AND u.x = t.x
);
CREATE TABLE t79384a (
  k int8 NOT NULL
);
CREATE TABLE t79384b (
  a int8,
  b int8,
  c int8
);
CREATE INDEX ON t79384b (a, b, c);
INSERT INTO t79384a VALUES (1);
INSERT INTO t79384b VALUES (1, 1, 1);
SELECT k FROM t79384a INNER JOIN t79384b ON k = a AND b IN (1, 2, 3) AND c > 0;
CREATE TABLE items (
    id        int8 NOT NULL PRIMARY KEY,
    chat_id   int8 NOT NULL,
    author_id int8 NOT NULL
);
CREATE INDEX chat_id_idx ON items (chat_id);
CREATE TABLE views (
    chat_id int8 NOT NULL,
    user_id int8 NOT NULL,
    PRIMARY KEY (chat_id, user_id)
);
INSERT INTO views(chat_id, user_id) VALUES (1, 1);
INSERT INTO items(id, chat_id, author_id) VALUES
(1, 1, 1),
(2, 1, 1),
(3, 1, 1);
SELECT (SELECT count(items.id)
        FROM items
        WHERE items.chat_id = views.chat_id
          AND items.author_id != views.user_id)
FROM views
WHERE chat_id = 1
  AND user_id = 1;
SELECT * FROM views LEFT JOIN items
ON items.chat_id = views.chat_id
AND items.author_id != views.user_id
WHERE views.chat_id = 1 and views.user_id = 1;
CREATE TABLE xyz (x int8, y int8, z int8, PRIMARY KEY(x, y, z));
CREATE TABLE uvw (u int8, v int8, w int8, PRIMARY KEY(u, v, w));
INSERT INTO xyz VALUES (1, 1, 1), (1, 1, 2), (1, 2, 3), (2, 1, 4), (2, 1, 5), (2, 1, 6), (3, 1, 7);
INSERT INTO uvw VALUES (1, 1, 1), (1, 2, 2), (1, 2, 3), (2, 1, 4), (2, 1, 5), (2, 2, 6), (2, 2, 7);
SELECT * FROM xyz INNER JOIN uvw ON x = u ORDER BY x, y DESC, z, u, v, w DESC;
SELECT * FROM xyz INNER JOIN uvw ON x = u AND y = v ORDER BY u, x, v, y DESC, z, w DESC;
SELECT a, b, c, d, e, f FROM abc INNER JOIN def ON f <= a ORDER BY a, b, c, d, e, f;
SELECT a, b, c, d, e, f FROM def INNER JOIN abc ON a >= f ORDER BY a, b, c, d, e, f;
SELECT a, b, c, d, e, f FROM abc INNER JOIN def ON f < a ORDER BY a, b, c, d, e, f;
SELECT a, b, c, d, e, f FROM def INNER JOIN abc ON a > f ORDER BY a, b, c, d, e, f;
SELECT * FROM def INNER JOIN abc ON a >= d;
SELECT * FROM def INNER JOIN abc ON a > d;
SELECT * FROM def INNER JOIN abc ON a >= d;
SELECT * FROM def INNER JOIN abc ON a < d;
SELECT * FROM def INNER JOIN abc ON a <= d;
SELECT a, b, c, d, e, f FROM abc INNER JOIN def ON f < a AND f >= b ORDER BY a, b, c, d, e, f;
SELECT a, b, c, d, e, f FROM def INNER JOIN abc ON f < a AND f >= b ORDER BY a, b, c, d, e, f;
SELECT * FROM abc INNER JOIN def ON f < 2 AND f >= b;
SELECT * FROM def INNER JOIN abc ON a < 2 AND a >= d;
SELECT * FROM abc INNER JOIN def ON f = c AND e >= b;
SELECT a, b, c, d, e, f FROM abc INNER JOIN def ON f = a AND e >= c ORDER BY a, b, c, d, e, f;
SELECT a, b, c, d, e, f FROM def INNER JOIN abc ON f = a AND e >= c ORDER BY a, b, c, d, e, f;
SELECT * FROM def INNER JOIN def_e_desc AS def2 ON def.f = def2.f AND def2.e < def.d;
SELECT * FROM def INNER JOIN def_e_desc AS def2
ON def.f = def2.f AND def2.e <= def.d ORDER BY def.d, def.e, def.f, def2.d, def2.e, def2.f;
SELECT * FROM def INNER JOIN def_e_desc AS def2 ON def.f = def2.f AND def2.e > def.d;
SELECT * FROM def INNER JOIN def_e_desc AS def2 ON def.f = def2.f AND def2.e >= def.d;
SELECT * FROM (SELECT * FROM (VALUES (-9223372036854775807::int8), (9223372036854775807::int8))) v(x)
LEFT JOIN abc ON a < x;
SELECT * FROM (SELECT * FROM (VALUES (-9223372036854775807::int8), (9223372036854775807::int8))) v(x)
LEFT JOIN abc ON a > x;
SELECT * FROM (SELECT * FROM (VALUES (-9223372036854775807::int8), (9223372036854775807::int8))) v(x)
LEFT JOIN def_e_desc ON f IN (1, 2) AND e < x;
SELECT * FROM (SELECT * FROM (VALUES (-9223372036854775807::int8), (9223372036854775807::int8))) v(x)
LEFT JOIN def_e_desc ON f IN (1, 2) AND e > x;
SELECT * FROM abc INNER JOIN def_e_decimal ON f = b AND e <= a::DECIMAL ORDER BY a, b, c, d, e, f;
SELECT * FROM abc INNER JOIN def_e_decimal ON f = b AND e >= a::DECIMAL ORDER BY a, b, c, d, e, f;
SELECT * FROM abc INNER JOIN def_e_decimal ON f = b AND e < a::DECIMAL ORDER BY a, b, c, d, e, f;
SELECT * FROM abc INNER JOIN def_e_decimal ON f = b AND e > a::DECIMAL ORDER BY a, b, c, d, e, f;
SELECT * FROM abc INNER JOIN float_xy ON x <= a::FLOAT ORDER BY a, b, c, x, y;
SELECT * FROM abc INNER JOIN float_xy ON x >= a::FLOAT ORDER BY a, b, c, x, y;
SELECT * FROM abc INNER JOIN float_xy ON x < a::FLOAT ORDER BY a, b, c, x, y;
SELECT * FROM abc INNER JOIN float_xy ON x > a::FLOAT ORDER BY a, b, c, x, y;
SELECT * FROM string_xy xy1 INNER JOIN string_xy xy2 ON xy2.x < xy1.x ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM string_xy xy1 INNER JOIN string_xy xy2 ON xy2.x > xy1.x ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM string_xy xy1 INNER JOIN string_xy xy2 ON xy2.x <= xy1.x ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM string_xy xy1 INNER JOIN string_xy xy2 ON xy2.x >= xy1.x ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM time_xy xy1 INNER JOIN time_xy xy2 ON xy2.x < xy1.x ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM time_xy xy1 INNER JOIN time_xy xy2 ON xy2.x > xy1.x ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM time_xy xy1 INNER JOIN time_xy xy2 ON xy2.x <= xy1.x ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM time_xy xy1 INNER JOIN time_xy xy2 ON xy2.x >= xy1.x ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM time_xy xy1 INNER JOIN time_xy xy2 ON xy2.y < xy1.y ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM time_xy xy1 INNER JOIN time_xy xy2 ON xy2.y > xy1.y ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM time_xy xy1 INNER JOIN time_xy xy2 ON xy2.y <= xy1.y ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
SELECT * FROM time_xy xy1 INNER JOIN time_xy xy2 ON xy2.y >= xy1.y ORDER BY xy1.x, xy1.y, xy2.x, xy2.y;
CREATE TABLE t108489_1 (k1 int8 PRIMARY KEY);
CREATE TABLE t108489_2 (k2 int8 PRIMARY KEY, i2 int8, u2 int8);
CREATE INDEX ON t108489_2 (i2, u2);
CREATE UNIQUE INDEX ON t108489_2 (u2);
CREATE TABLE t108489_3 (k3 int8 PRIMARY KEY, i3 int8, u3 int8, v3 int8, w3 int8);
CREATE INDEX ON t108489_3 (i3, u3) INCLUDE (v3, w3);
CREATE UNIQUE INDEX ON t108489_3 (u3);
INSERT INTO t108489_1 VALUES (1);
INSERT INTO t108489_2 VALUES (1, 1, 1);
INSERT INTO t108489_3 VALUES (1, 1, 1, 1, 1);
SELECT k2 FROM t108489_1 INNER JOIN t108489_2 ON i2 = k1 AND u2 = 1 WHERE k1 = 1;
SELECT k3 FROM t108489_1 INNER JOIN t108489_3 ON i3 = k1 AND u3 = 1 WHERE k1 = 1;
SELECT k3, w3 FROM t108489_1 INNER JOIN t108489_3 ON i3 = k1 AND u3 = 1 WHERE k1 = 1;
SELECT k3, v3, w3 FROM t108489_1 INNER JOIN t108489_3 ON i3 = k1 AND u3 = 1 WHERE k1 = 1;
CREATE TABLE l_113013 (r_id int8, l_id int8, PRIMARY KEY (r_id, l_id));
CREATE INDEX l_id_idx ON l_113013 (l_id);
CREATE TABLE r_113013 (id int8 PRIMARY KEY, c1 TEXT NOT NULL, c2 TEXT NOT NULL, c3 TEXT NOT NULL);
INSERT INTO l_113013 VALUES (1, 1), (2, 1);
INSERT INTO r_113013 VALUES (1, 'c1', 'c2', repeat('c3', 2000)), (2, 'c1', 'c2', 'c3');
SELECT length(c1), length(c3) FROM l_113013 l INNER JOIN r_113013 r ON l.r_id = r.id WHERE l.l_id = 1;
CREATE TABLE l_101823 (a int8, b int8, PRIMARY KEY (a, b));
INSERT INTO l_101823 VALUES (1, 1);
CREATE TABLE r_101823 (k int8 PRIMARY KEY, u int8, v int8, w BOOL);
CREATE UNIQUE INDEX ON r_101823 (u);
CREATE UNIQUE INDEX ON r_101823 (u, v, w);
INSERT INTO r_101823 VALUES (1, 1, 1, false);
SELECT count(v) FROM l_101823 LEFT JOIN r_101823 ON a = u AND b = v;
DROP TABLE abc;
DROP TABLE def;
DROP TABLE def_e_desc;
DROP TABLE def_e_decimal;
DROP TABLE float_xy;
DROP TABLE string_xy;
DROP TABLE time_xy;
DROP TABLE gh;
DROP TABLE data;
DROP TABLE foo;
DROP TABLE bar;
DROP TABLE books;
DROP TABLE books2;
DROP TABLE authors;
DROP TABLE small;
DROP TABLE large;
DROP TABLE t;
DROP TABLE u;
DROP TABLE tab4;
DROP TABLE t59615;
DROP TABLE t78681;
DROP TABLE lookup_expr;
DROP TABLE t79384a;
DROP TABLE t79384b;
DROP TABLE items;
DROP TABLE views;
DROP TABLE xyz;
DROP TABLE uvw;
DROP TABLE t108489_1;
DROP TABLE t108489_2;
DROP TABLE t108489_3;
DROP TABLE l_113013;
DROP TABLE r_113013;
DROP TABLE l_101823;
DROP TABLE r_101823;

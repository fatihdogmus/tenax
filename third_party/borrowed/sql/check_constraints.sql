-- From https://github.com/cockroachdb/cockroach/blob/v23.2.15/pkg/sql/logictest/testdata/logic_test/check_constraints
-- Modified by the Tenax authors: only statements that PostgreSQL has, in PostgreSQL's syntax; the parts with generated columns and with rows as values are left out for now.
-- The Business Source License of the original (see COCKROACH-BSL.txt) changed to the Apache License 2.0 on 2026-10-01.

-- column CHECK constraints

CREATE TABLE t1 (a INT CHECK (a > 0), to_delete INT, b INT CHECK (b < 0) CHECK (b > -100));

INSERT INTO t1 VALUES ('3.3', 0, -1);

INSERT INTO t1 VALUES ('3', 0, -1);

INSERT INTO t1 VALUES (3, 0, -1);

ALTER TABLE t1 DROP COLUMN to_delete;

INSERT INTO t1 (a, b) VALUES (4, -2);

INSERT INTO t1 VALUES (-3, -1);

INSERT INTO t1 VALUES (3, 1);

INSERT INTO t1 VALUES (3, -101);

INSERT INTO t1 (b, a) VALUES (-2, 4);

INSERT INTO t1 (a) VALUES (10);

INSERT INTO t1 (b) VALUES (-1);

CREATE TABLE t2 (a INT DEFAULT -1 CHECK (a >= 0), b INT CHECK (b <= 0), CHECK (b < a));

INSERT INTO t2 (b) VALUES (-2);

-- Rename column with check constraint

ALTER TABLE t2 RENAME COLUMN b TO c;

INSERT INTO t2 (a, c) VALUES (2, 1);

INSERT INTO t2 (a, c) VALUES (0, 0);

INSERT INTO t2 (a, c) VALUES (2, -1);

CREATE TABLE t3 (a INT, b INT CHECK (b < a));

INSERT INTO t3 (a, b) VALUES (3, 2);

INSERT INTO t3 (a, b) VALUES (2, 3);

-- Verify we don't accept count(*)
CREATE TABLE t4 (a INT, b INT CHECK (count(*) = 1));

-- no subqueries either.
CREATE TABLE t4 (a INT, b INT CHECK (EXISTS (SELECT * FROM t2)));

-- non-boolean expressions are errors
CREATE TABLE t4 (a INT CHECK(1));

CREATE TABLE t4 (a INT CHECK(a));

-- Function calls in CHECK are okay.
CREATE TABLE calls_func (a INT CHECK(abs(a) < 2));

INSERT INTO calls_func VALUES (1), (-1);

INSERT INTO calls_func VALUES (-5);

-- Aggregate function calls in CHECK are not ok.
CREATE TABLE bad (a INT CHECK(sum(a) > 1));

-- Window function calls in CHECK are not ok.
CREATE TABLE bad (a INT CHECK(sum(a) OVER () > 1));

-- fail on bad check types
CREATE TABLE t4 (a INT CHECK (false - true));

CREATE TABLE t4 (a INT, CHECK (a < b), CHECK (a+b+c+d < 20));

CREATE TABLE t4 (a INT, b INT DEFAULT 5, c INT, d INT, CHECK (a < b), CONSTRAINT "all" CHECK (a+b+c+d < 20));

INSERT INTO t4 (a, b) VALUES (2, 3);

INSERT INTO t4 (a) VALUES (6);

INSERT INTO t4 VALUES (1, 2, 3, 4);

INSERT INTO t4 VALUES (NULL, 2, 22, NULL);

INSERT INTO t4 VALUES (1, 2, 3, 19);

SELECT * FROM t3;

UPDATE t3 SET b = 3 WHERE a = 3;

UPDATE t3 SET b = 1 WHERE a = 3;

UPDATE t4 SET a = 2 WHERE c = 3;

UPDATE t4 SET a = 0 WHERE c = 3;

CREATE TABLE t5 (k INT PRIMARY KEY, a INT, b int CHECK (a > b));

INSERT INTO t5 VALUES (1, 10, 20) ON CONFLICT (k) DO NOTHING;

INSERT INTO t5 VALUES (1, 10, 9) ON CONFLICT (k) DO NOTHING;

-- We only check constraints if an insert or update actually occurs.
INSERT INTO t5 VALUES (1, 10, 20) ON CONFLICT (k) DO NOTHING;

INSERT INTO t5 VALUES (2, 11, 12) ON CONFLICT (k) DO UPDATE SET b = 12 WHERE t5.k = 2;

INSERT INTO t5 VALUES (2, 11, 12) ON CONFLICT (k) DO UPDATE SET a = excluded.a, b = excluded.b;

INSERT INTO t5 VALUES (2, 11, 10) ON CONFLICT (k) DO UPDATE SET a = excluded.a, b = excluded.b;

SELECT * FROM t5 ORDER BY k;

INSERT INTO t5 VALUES (2, 11, 9) ON CONFLICT (k) DO UPDATE SET a = excluded.a, b = excluded.b;

SELECT * FROM t5 ORDER BY k;

INSERT INTO t5 VALUES (2, 11, 12) ON CONFLICT (k) DO UPDATE SET b = 12 WHERE t5.k = 2;

INSERT INTO t5 VALUES (2, 11, 12) ON CONFLICT (k) DO UPDATE SET a = excluded.a, b = excluded.b;

INSERT INTO t5 VALUES (2, 11, 12) ON CONFLICT (k) DO UPDATE SET a = excluded.a, b = excluded.b;

SELECT * FROM t5 ORDER BY k;

CREATE TABLE t6 (x INT CHECK (x = (SELECT 1)));

-- Check auto-generated constraint names.

CREATE TABLE t7 (
  x INT,
  y INT,
  z INT,
  CHECK (x > 0),
  CHECK (x + y > 0),
  CHECK (y + z > 0),
  CHECK (y + z = 0),
  CONSTRAINT named_constraint CHECK (z = 1)
);

-- Check that table references are dequalified in their stored representation.

CREATE TABLE t8 (
  a INT,
  CHECK (different_table.a > 0)
);

CREATE TABLE t8 (
  a INT,
  CHECK (different_database.t8.a > 0)
);

CREATE TABLE t8 (
  a INT,
  CHECK (a > 0),
  CHECK (t8.a > 0)
);

CREATE SCHEMA test2;

CREATE TABLE test2.t (
  a INT,
  CHECK (a > 0),
  CHECK (t.a > 0),
  CHECK (test2.t.a > 0)
);

-- Use multiple column families.

CREATE TABLE t9 (
  a INT PRIMARY KEY,
  b INT,
  c INT,
  d INT,
  e INT,
  CHECK (a > b),
  CHECK (d IS NULL)
);

INSERT INTO t9 VALUES (5, 3);

INSERT INTO t9 VALUES (6, 7);

UPDATE t9 SET b = 4 WHERE a = 5;

UPDATE t9 SET b = 6 WHERE a = 5;

UPDATE t9 SET a = 7 WHERE a = 4;

UPDATE t9 SET a = 2 WHERE a = 5;

-- Regression test for #36293. Make sure we don't panic with a false check
-- constraint.
CREATE TABLE t36293 (x bool);

ALTER TABLE t36293
  ADD COLUMN y INT
  CHECK (
    CASE
    WHEN false
    THEN x
    ELSE false
    END
  );

-- Regression test for #51690. Make sure we don't panic when a check constraint
-- errors during an insert using the fast path.
CREATE TABLE t51690(x INT, y INT, CHECK(x / y = 1));

INSERT INTO t51690 VALUES (1, 0);

-- Regression test for #67100. Inserts should fail when a check constraint always
-- evaluates to false.

CREATE TABLE t67100a (a INT, CHECK (false));
CREATE TABLE t67100b (a INT, CHECK (true AND 0 > 1));

INSERT INTO t67100a VALUES (1);

INSERT INTO t67100a VALUES (1);

INSERT INTO t67100b VALUES (1);

INSERT INTO t67100b VALUES (1);

CREATE TABLE t_91697(a OID);

ALTER TABLE t_91697 ADD CHECK (a < 123);

INSERT INTO t_91697 VALUES (321);

DROP TABLE t1, t2, t3, calls_func, t4, t5, t7, t8, t9, t36293, t51690, t67100a, t67100b, t_91697;
DROP TABLE test2.t;
DROP SCHEMA test2;

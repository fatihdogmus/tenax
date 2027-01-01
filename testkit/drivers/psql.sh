#!/bin/bash
set -euo pipefail
exec 2>&1

host=$1
port=$2
server="host=$host port=$port"
trust="$server dbname=postgres user=postgres"
scram="$server dbname=postgres user=scram_user"

section() {
    printf '== %s\n' "$1"
}

run_psql() {
    local expected=$1 output status=0
    shift
    output=$(psql -X -w "$@" 2>&1) || status=$?
    output=${output//port $port/port PORT}
    output=${output//port \"$port\"/port \"PORT\"}
    if [[ -n $output ]]; then
        printf '%s\n' "$output"
    fi
    expect_status "$expected" "$status"
}

expect_status() {
    if (( $2 != $1 )); then
        printf 'surprise: psql ended with status %s, expected %s\n' "$2" "$1"
        exit 1
    fi
}

refused() {
    run_psql 2 -c 'SELECT 1' "$server $1"
}

forget() {
    local output status=0
    output=$(psql -X -w -q -c "DROP $1 IF EXISTS $2 CASCADE" "$trust" 2>&1) || status=$?
    if (( status != 0 )); then
        printf '%s\n' "$output"
    fi
    expect_status 0 "$status"
}

ended_early() {
    if (( SECONDS - $1 < 10 )); then
        printf 'ended early yes\n'
    else
        printf 'ended early no\n'
    fi
}

section 'connect with trust'
run_psql 0 "$trust" <<'SQL'
\echo server version name :SERVER_VERSION_NAME
\echo server version number :SERVER_VERSION_NUM
\echo user :USER
\echo database :DBNAME
\echo encoding :ENCODING
\encoding
SQL

section 'connect with a password'
run_psql 0 -e "$scram password='correct horse'" <<'SQL'
SELECT current_user, session_user;
SHOW is_superuser;
SQL

section 'wrong password'
refused "dbname=postgres user=scram_user password='wrong horse'"

section 'unknown user'
refused "dbname=postgres user=nobody_here"

section 'unknown user with a password'
refused "dbname=postgres user=scram_nobody password='correct horse'"

section 'unknown database'
refused "dbname=no_such_database user=postgres"

run_psql 0 -e "$trust" <<'SQL'
\echo '== simple query'
SELECT 1 AS one, 'text' AS two, true AS three, 9223372036854775807 AS four;
\echo :ROW_COUNT :SQLSTATE
;
\echo :ROW_COUNT :SQLSTATE
SELECT 1 AS one, 'text' AS two \gset got_
\echo :got_one :got_two
SELECT 1 AS one, 2 AS two \gx
SELECT 1 AS one, 'text'::text AS two, true AS three, 12.34::numeric(10,2) AS amount, 'hello'::varchar(5) AS short_text, '2026-01-01 00:00:00+00'::timestamptz AS at_time \gdesc
CREATE TABLE psql_gdesc_not_made (a int4) \gdesc
SELECT 1 FROM psql_gdesc_not_made \gdesc
\echo :SQLSTATE
SELECT 1 + \gdesc
\echo :SQLSTATE
SELECT $1, $2::int4 AS number \bind 'ignored' 'not_a_number' \gdesc

\echo '== several statements'
SELECT 1 AS a\; SELECT 2 AS b\; SHOW server_version;
SELECT 1\; SELECT 1/0\; SELECT 3;
\echo :SQLSTATE

\echo '== parameters'
SELECT $1::int2, $2::int4, $3::int8, $4::text, $5::varchar, $6::bool \bind -32768 -2147483648 -9223372036854775808 'çğü € 𝄞 "double" ''single'' back\\slash line\nbreak' 'çğü € 𝄞 "double" ''single'' back\\slash line\nbreak' false \g
SELECT $1::int2, $2::int4, $3::int8, $4::text, $5::varchar, $6::bool \bind 32767 2147483647 9223372036854775807 'çğü € 𝄞 "double" ''single'' back\\slash line\nbreak' 'çğü € 𝄞 "double" ''single'' back\\slash line\nbreak' true \g

\echo '== null and empty'
\pset null '<null>'
SELECT $1::text AS empty, $1::text AS again \bind '' \g
SELECT NULL AS nothing, '' AS empty, NULL::int4 AS number;
\pset null ''

\echo '== prepared statement'
SELECT $1::int4 + 1, $2::text \parse adds
\bind_named adds 1 'run 1' \g
\bind_named adds 2 'run 2' \g
\bind_named adds 3 'run 3' \g
\bind_named adds 4 'run 4' \g
\bind_named adds 5 'run 5' \g
\bind_named adds 6 'run 6' \g
\bind_named adds 7 'run 7' \g
\bind_named adds 8 'run 8' \g
\close_prepared adds
\bind_named adds 9 'run 9' \g
\echo :SQLSTATE

\echo '== row limit'
\set FETCH_COUNT 2
VALUES (1), (2), (3), (4), (5);
\echo :ROW_COUNT :SQLSTATE
VALUES (1), (2), (3), (1 / current_setting('lock_timeout')::int4), (5);
\echo :ROW_COUNT :SQLSTATE
\unset FETCH_COUNT

\echo '== pipeline'
\startpipeline
SELECT $1::int4 AS first \bind 1 \sendpipeline
SELECT $1::text AS second \bind 'two' \sendpipeline
SELECT $1::int4 * 2 AS third \bind 3 \sendpipeline
\echo :PIPELINE_COMMAND_COUNT :PIPELINE_SYNC_COUNT :PIPELINE_RESULT_COUNT
\syncpipeline
\echo :PIPELINE_COMMAND_COUNT :PIPELINE_SYNC_COUNT :PIPELINE_RESULT_COUNT
\getresults
\echo :PIPELINE_COMMAND_COUNT :PIPELINE_SYNC_COUNT :PIPELINE_RESULT_COUNT
\endpipeline
\startpipeline
SELECT $1::int4 AS first \bind 1 \sendpipeline
SELECT 1 / $1::int4 AS second \bind 0 \sendpipeline
SELECT $1::int4 AS third \bind 3 \sendpipeline
\syncpipeline
\getresults
\endpipeline
\echo :SQLSTATE
SELECT 1 AS after_pipeline;

\echo '== errors'
SELECT missing;
\if :ERROR
\echo failed :SQLSTATE
\else
\echo succeeded
\endif
SELECT 1 AS works;
\if :ERROR
\echo failed :SQLSTATE
\else
\echo succeeded
\endif
\echo :LAST_ERROR_SQLSTATE
\echo :LAST_ERROR_MESSAGE
SELEC 1;
SELECT 2 AS works;
SELECT 1/0;
SELECT 3 AS works;
SELECT 'x'::int4;
SELECT 4 AS works;
SELECT 1 + true;
SELECT 5 AS works;
SELECT 32767::int2 + 1::int2;
SELECT 6 AS works;
SELECT $1::int4 \bind 'abc' \g
SELECT 7 AS works;
SELECT $1::int4 \bind \g
SELECT 8 AS works;
\echo :LAST_ERROR_SQLSTATE
\echo :LAST_ERROR_MESSAGE
\set VERBOSITY sqlstate
SELECT missing;
SELECT 1/0;
\set VERBOSITY default

\echo '== error in a transaction'
BEGIN;
SELECT 1 AS good;
SELECT 1/0;
SELECT 2 AS refused;
\echo :SQLSTATE
ROLLBACK;
SELECT 3 AS again;
\set AUTOCOMMIT off
SELECT 1 AS good;
SELECT 1/0;
SELECT 2 AS refused;
\echo :SQLSTATE
ROLLBACK;
SELECT 3 AS again;
ROLLBACK;
\set AUTOCOMMIT on

\echo '== commit'
BEGIN;
SELECT 1 AS a;
COMMIT;
COMMIT;
ROLLBACK;
\set AUTOCOMMIT off
SELECT 2 AS a;
COMMIT;
COMMIT;
\set AUTOCOMMIT on
BEGIN;
SELECT 1/0;
COMMIT;
SELECT 3 AS a;
SQL

section 'table'
forget TABLE psql_table
run_psql 0 -e "$trust" <<'SQL'
\echo form text
\pset null '<null>'
CREATE TABLE psql_table (id int4 PRIMARY KEY, big int8, label text, flag bool, amount numeric);
INSERT INTO psql_table VALUES ($1, $2, $3, $4, $5) \bind 5 5000000000 fifth false 99999999999999999999.5 \g
INSERT INTO psql_table VALUES ($1, NULL, NULL, NULL, NULL) \bind 2 \g
INSERT INTO psql_table VALUES ($1, $2, $3, $4, $5) \bind 1 9223372036854775807 first true 12345.6789 \g
INSERT INTO psql_table VALUES ($1, $2, $3, $4, $5) \bind 4 0 '' true 100.00 \g
INSERT INTO psql_table VALUES ($1, $2, $3, $4, $5) \bind 3 -9223372036854775808 'çğü € 𝄞 "double" ''single'' back\\slash line\nbreak' false -0.000001 \g
SELECT id, big, label, flag, amount FROM psql_table ORDER BY id;
UPDATE psql_table SET amount = amount + $1, label = $2 WHERE id >= $3 \bind 1.5 changed 3 \g
\echo :ROW_COUNT
UPDATE psql_table SET label = $1 WHERE id = $2 \bind nobody 99 \g
\echo :ROW_COUNT
DELETE FROM psql_table WHERE flag = $1 \bind false \g
\echo :ROW_COUNT
INSERT INTO psql_table VALUES ($1, $2, $3, $4, $5) RETURNING id, big, label, flag, amount \bind 6 -1 sixth true 7.25 \g
\echo :ROW_COUNT
SELECT id, big, label, flag, amount FROM psql_table ORDER BY id;
DROP TABLE psql_table;
SELECT id FROM psql_table;
\echo :SQLSTATE
SQL
forget SCHEMA psql_meta
run_psql 0 -e "$trust" <<'SQL'
CREATE SCHEMA psql_meta;
CREATE TABLE psql_meta.items (
    id int8 GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    serial_no serial,
    code varchar(20) NOT NULL DEFAULT 'none',
    price numeric(10,2) DEFAULT 0.00,
    note text,
    rank int4 NOT NULL DEFAULT 0,
    CONSTRAINT items_price_check CHECK (price IS NULL OR price >= 0),
    CONSTRAINT items_code_unique UNIQUE (code)
);
CREATE TABLE psql_meta.child (
    id int4 PRIMARY KEY,
    item_id int8 NOT NULL REFERENCES psql_meta.items (id) ON DELETE CASCADE,
    alt_item_id int8,
    CONSTRAINT child_alt_fkey FOREIGN KEY (alt_item_id) REFERENCES psql_meta.items (id) DEFERRABLE INITIALLY DEFERRED
);
CREATE INDEX items_note_partial_idx ON psql_meta.items (note) WHERE note IS NOT NULL;
CREATE INDEX items_lower_code_idx ON psql_meta.items (lower(code));
CREATE INDEX items_rank_desc_idx ON psql_meta.items (rank DESC NULLS LAST) INCLUDE (price);
CREATE VIEW psql_meta.item_view AS SELECT id, code, price FROM psql_meta.items;
CREATE SEQUENCE psql_meta.standalone_seq START WITH 10 INCREMENT BY 2;
CREATE TABLE psql_meta."Mixed Table" (id int4 PRIMARY KEY, "Label Text" text);
COMMENT ON TABLE psql_meta.items IS 'main items table';
COMMENT ON COLUMN psql_meta.items.code IS 'unique item code';
COMMENT ON VIEW psql_meta.item_view IS 'summary view of items';
COMMENT ON INDEX psql_meta.items_rank_desc_idx IS 'ranked index with include';
\d psql_meta.items
\d psql_meta.child
\d psql_meta."Mixed Table"
\d psql_meta.item_view
\d psql_meta.standalone_seq
\d psql_meta.items_rank_desc_idx
\d+ psql_meta.items
\d+ psql_meta.item_view
\d+ psql_meta.items_rank_desc_idx
\dt psql_meta.*
\di psql_meta.*
\dv psql_meta.*
\ds psql_meta.*
\d psql_meta.*
\dn psql_meta
\d psql_meta.missing
\dt psql_meta.ch*
SET search_path = psql_meta;
\d items
RESET search_path;
DROP SCHEMA psql_meta CASCADE;
SQL

section 'savepoints'
forget TABLE psql_saved
run_psql 0 -e "$trust" <<'SQL'
CREATE TABLE psql_saved (id int4 PRIMARY KEY, label text);
BEGIN;
INSERT INTO psql_saved VALUES (1, 'kept');
SAVEPOINT before_error;
UPDATE psql_saved SET label = 'changed' WHERE id = 1;
INSERT INTO psql_saved VALUES (2, 'undone');
INSERT INTO psql_saved VALUES (1, 'duplicate');
\echo :SQLSTATE
SELECT 1 AS refused;
\echo :SQLSTATE
ROLLBACK TO SAVEPOINT before_error;
SELECT id, label FROM psql_saved ORDER BY id;
SAVEPOINT released;
INSERT INTO psql_saved VALUES (3, 'released');
RELEASE SAVEPOINT released;
SAVEPOINT outer_point;
SAVEPOINT inner_point;
INSERT INTO psql_saved VALUES (4, 'released and then undone');
RELEASE SAVEPOINT inner_point;
SELECT id, label FROM psql_saved ORDER BY id;
ROLLBACK TO SAVEPOINT inner_point;
\echo :SQLSTATE
ROLLBACK TO SAVEPOINT outer_point;
INSERT INTO psql_saved VALUES (5, 'after');
COMMIT;
SELECT id, label FROM psql_saved ORDER BY id;
DROP TABLE psql_saved;
SQL

section 'a lost snapshot'
forget TABLE psql_lost
export trust
run_psql 0 -q "$trust" <<'SQL'
CREATE TABLE psql_lost (id int4 PRIMARY KEY, v int4);
INSERT INTO psql_lost VALUES (1, 10), (2, 20);
\set VERBOSITY sqlstate
BEGIN ISOLATION LEVEL SERIALIZABLE;
\echo begin :SQLSTATE
SAVEPOINT before_reading;
\echo savepoint :SQLSTATE
SELECT v FROM psql_lost ORDER BY id \g /dev/null
\echo first read :SQLSTATE
UPDATE psql_lost SET v = 11 WHERE id = 1;
\echo first change :SQLSTATE
\! psql -X -w -q -o /dev/null -v VERBOSITY=sqlstate -c 'BEGIN ISOLATION LEVEL SERIALIZABLE' -c 'SELECT v FROM psql_lost ORDER BY id' -c 'UPDATE psql_lost SET v = 21 WHERE id = 2' -c 'COMMIT' -c '\echo second commit :SQLSTATE' "$trust"
\! sleep 7
SELECT v FROM psql_lost ORDER BY id \g /dev/null
\echo next select :SQLSTATE
ROLLBACK TO SAVEPOINT before_reading;
\echo rollback to :SQLSTATE
SELECT v FROM psql_lost ORDER BY id \g /dev/null
\echo same select again :SQLSTATE
ROLLBACK TO SAVEPOINT before_reading;
\echo rollback to :SQLSTATE
SELECT 1 \g /dev/null
\echo select 1 :SQLSTATE
COMMIT;
\echo commit :SQLSTATE
SQL
run_psql 0 -c 'SELECT id, v FROM psql_lost ORDER BY id' "$trust"
run_psql 0 -q -c 'DROP TABLE psql_lost' "$trust"

section 'isolation level'
run_psql 0 -e "$trust" <<'SQL'
SHOW transaction_isolation;
SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;
BEGIN;
SHOW transaction_isolation;
COMMIT;
SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL READ COMMITTED;
BEGIN;
SHOW transaction_isolation;
COMMIT;
SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL REPEATABLE READ;
BEGIN;
SHOW transaction_isolation;
COMMIT;
SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN;
SHOW transaction_isolation;
COMMIT;
RESET default_transaction_isolation;
BEGIN ISOLATION LEVEL READ UNCOMMITTED;
SHOW transaction_isolation;
COMMIT;
BEGIN ISOLATION LEVEL READ COMMITTED;
SHOW transaction_isolation;
COMMIT;
BEGIN ISOLATION LEVEL REPEATABLE READ;
SHOW transaction_isolation;
COMMIT;
BEGIN ISOLATION LEVEL SERIALIZABLE;
SHOW transaction_isolation;
COMMIT;
BEGIN ISOLATION LEVEL SERIALIZABLE READ ONLY DEFERRABLE;
SHOW transaction_isolation;
SHOW transaction_read_only;
SHOW transaction_deferrable;
COMMIT;
SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY, DEFERRABLE;
BEGIN;
SHOW transaction_read_only;
SHOW transaction_deferrable;
COMMIT;
RESET default_transaction_read_only;
RESET default_transaction_deferrable;
SHOW transaction_read_only;
SHOW transaction_deferrable;
SQL

section 'application name'
run_psql 0 -e "$trust application_name=drivers" <<'SQL'
SHOW application_name;
SET application_name = 'changed';
SHOW application_name;
RESET application_name;
SHOW application_name;
SQL

section 'time zone'
time_zone() {
    run_psql 0 -e "$1" <<'SQL'
SHOW timezone;
SET TIME ZONE 'America/New_York';
SHOW timezone;
RESET timezone;
SHOW timezone;
SQL
}
PGTZ=Europe/Istanbul time_zone "$trust"
time_zone "$trust options='-c TimeZone=Asia/Tokyo'"

section 'cancel'
started=$SECONDS
psql -X -w -e -c 'SELECT pg_sleep(30)' -c '\echo :SQLSTATE' -c "SET application_name = 'after cancel'" "$trust" &
cancelled=$!
sleep 0.5
kill -INT "$cancelled"
status=0
wait "$cancelled" || status=$?
ended_early "$started"
printf 'psql ended with status %s\n' "$status"
expect_status 1 "$status"
run_psql 0 -e "$trust" <<'SQL'
\! kill -INT $PPID
SELECT 1 AS after_idle_cancel;
SQL

section 'query timeout'
started=$SECONDS
run_psql 0 -e "$trust" <<'SQL'
SET statement_timeout = 500;
SELECT pg_sleep(30);
\echo :SQLSTATE
SET statement_timeout = 0;
SELECT pg_sleep(0.6);
SQL
ended_early "$started"

section 'reconnect'
run_psql 0 -e "$trust" <<'SQL'
SET application_name = 'before reconnect';
SHOW application_name;
\c
SHOW application_name;
SELECT 1 AS after_reconnect;
SQL

printf '== end\n'

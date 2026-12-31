#!/usr/bin/env python3
import contextlib
import os
import sys
import tempfile
import threading
import time
from decimal import Decimal

import psycopg
from psycopg import pq

HOST, PORT = sys.argv[1], sys.argv[2]

SPECIAL_TEXT = "çğü € 𝄞 'single' \"double\" back\\slash line\nbreak"
SMALLEST = (-32768, -2147483648, -9223372036854775808, SPECIAL_TEXT, SPECIAL_TEXT, False)
LARGEST = (32767, 2147483647, 9223372036854775807, SPECIAL_TEXT, SPECIAL_TEXT, True)

REPORTED = (
    "server_version",
    "server_encoding",
    "client_encoding",
    "DateStyle",
    "integer_datetimes",
    "standard_conforming_strings",
    "is_superuser",
    "session_authorization",
    "in_hot_standby",
)


def section(name):
    print(f"== {name}")


def escaped(value):
    if value is None:
        return "<null>"
    return str(value).replace("\n", "\\n")


def show(cursor):
    if cursor.pgresult is not None and cursor.pgresult.status == pq.ExecStatus.EMPTY_QUERY:
        print("empty query")
        return
    if cursor.description is not None:
        show_columns(cursor)
        for row in cursor.fetchall():
            show_row(row)
    print(f"tag {cursor.statusmessage}")


def show_columns(cursor):
    print("columns " + " ".join(f"{column.name}:{column.type_code}" for column in cursor.description))


def show_row(row):
    print("row | " + " | ".join(escaped(value) for value in row))


def show_report(kind, diagnostic):
    print(f"{kind} {diagnostic.sqlstate} {diagnostic.message_primary}")
    for label, value in (
        ("detail", diagnostic.message_detail),
        ("hint", diagnostic.message_hint),
        ("position", diagnostic.statement_position),
        ("context", diagnostic.context),
        ("internal position", diagnostic.internal_position),
        ("internal query", diagnostic.internal_query),
        ("schema", diagnostic.schema_name),
        ("table", diagnostic.table_name),
        ("column", diagnostic.column_name),
        ("datatype", diagnostic.datatype_name),
        ("constraint", diagnostic.constraint_name),
        ("severity", diagnostic.severity),
    ):
        if value is not None:
            print(f"  {label} {value}")


def show_error(error):
    if error.sqlstate is None:
        print(f"error - {str(error).replace(f'port {PORT} ', 'port PORT ')}")
    else:
        show_report("error", error.diag)
    print(f"  class {type(error).__name__}")


def show_notice(diagnostic):
    show_report("notice", diagnostic)


@contextlib.contextmanager
def planned_failure():
    try:
        yield
    except psycopg.DatabaseError as error:
        show_error(error)


def show_transaction(conn):
    names = {
        pq.TransactionStatus.IDLE: "idle",
        pq.TransactionStatus.INTRANS: "open",
        pq.TransactionStatus.INERROR: "failed",
    }
    print(f"transaction {names[conn.info.transaction_status]}")


def show_parameter(conn, name):
    value = conn.info.parameter_status(name)
    print(f"parameter {name} {'<null>' if value is None else value}")


def login(user="postgres", dbname="postgres", **settings):
    conn = psycopg.connect(host=HOST, port=PORT, user=user, dbname=dbname, **settings)
    conn.add_notice_handler(show_notice)
    return conn


def refused(**settings):
    try:
        login(**settings).close()
    except psycopg.OperationalError as error:
        show_error(error)
    else:
        raise SystemExit("surprise: the login was not refused")


def start_trace(conn):
    stream = tempfile.TemporaryFile()
    conn.pgconn.trace(stream.fileno())
    conn.pgconn.set_trace_flags(pq.Trace.SUPPRESS_TIMESTAMPS | pq.Trace.REGRESS_MODE)
    return stream


def end_trace(conn, stream):
    conn.pgconn.untrace()
    with stream:
        stream.seek(0)
        for line in stream.read().decode().splitlines():
            print(f"trace {line}")


def connect_with_trust(conn):
    print(f"server version {conn.info.server_version}")
    print(f"protocol version {conn.pgconn.protocol_version}")
    print(f"full protocol version {conn.info.full_protocol_version}")
    for name in REPORTED:
        show_parameter(conn, name)
    show_transaction(conn)


def connect_with_a_password():
    conn = login(user="scram_user", password="correct horse")
    print(f"used password {conn.pgconn.used_password}")
    show(conn.execute("SELECT current_user, session_user"))
    show_parameter(conn, "is_superuser")
    conn.commit()
    conn.close()


def refused_logins():
    section("wrong password")
    refused(user="scram_user", password="wrong horse")
    section("unknown user")
    refused(user="nobody_here")
    section("unknown user with a password")
    refused(user="scram_nobody", password="correct horse")
    section("unknown database")
    refused(dbname="no_such_database")


def simple_query(conn):
    show(conn.execute("SELECT 1 AS one, 'text' AS two, true AS three, 9223372036854775807 AS four"))
    show(conn.execute(""))
    conn.commit()


def several_statements(conn):
    cursor = conn.execute("SELECT 1 AS a; SELECT 2 AS b; SHOW server_version")
    show(cursor)
    while cursor.nextset():
        show(cursor)
    conn.commit()
    with planned_failure():
        conn.execute("SELECT 1; SELECT 1/0; SELECT 3")
    show_transaction(conn)
    conn.rollback()


def parameters(conn):
    text = "SELECT %t::int2, %t::int4, %t::int8, %t::text, %t::varchar, %t::bool"
    binary = "SELECT %b::int2, %b::int4, %b::int8, %b::text, %b::varchar, %b::bool"
    client = "SELECT (%s)::int2, (%s)::int4, (%s)::int8, (%s)::text, (%s)::varchar, (%s)::bool"
    for values in (SMALLEST, LARGEST):
        show(conn.cursor().execute(text, values))
        show(conn.cursor(binary=True).execute(binary, values))
        show(psycopg.ClientCursor(conn).execute(client, values))
    conn.commit()


def null_and_empty(conn):
    show(conn.cursor().execute("SELECT %s::text, %s::text", (None, "")))
    show(conn.cursor(binary=True).execute("SELECT %b::text, %b::text", (None, "")))
    show(psycopg.ClientCursor(conn).execute("SELECT %s::text, %s::text", (None, "")))
    show(conn.execute("SELECT NULL, '', NULL::int4"))
    conn.commit()


def prepared_statement(conn):
    print(f"prepare threshold {conn.prepare_threshold}")
    trace = start_trace(conn)
    for attempt in range(1, 9):
        show(conn.execute("SELECT %s::int4 + 1, %s::text", (attempt, f"run {attempt}")))
    conn.prepared_max = 0
    show(conn.execute("SELECT 1 AS after_close"))
    conn.prepared_max = 100
    conn.commit()
    end_trace(conn, trace)
    conn.prepare_threshold = None


def stream_in_portions(conn, query):
    cursor = conn.cursor()
    portion = None
    for row in cursor.stream(query, size=2):
        if cursor.pgresult is not portion:
            portion = cursor.pgresult
            print(f"portion {portion.ntuples}")
            show_columns(cursor)
        show_row(row)


def row_limit(conn):
    for query in (
        "VALUES (1), (2), (3), (4), (5)",
        "VALUES (1), (2), (3), (1 / current_setting('lock_timeout')::int4), (5)",
    ):
        with planned_failure():
            stream_in_portions(conn, query)
        show_transaction(conn)
        conn.rollback()


def pipeline(conn):
    with conn.pipeline():
        cursors = [
            conn.execute("SELECT %s::int4 AS first", (1,)),
            conn.execute("SELECT %s::text AS second", ("two",)),
            conn.execute("SELECT %s::int4 * 2 AS third", (3,)),
        ]
    for cursor in cursors:
        show(cursor)
    conn.commit()

    with conn.pipeline() as running:
        cursors = [
            conn.execute("SELECT pg_sleep(0.3), %s::int4 AS first", (1,)),
            conn.execute("SELECT 1 / %s::int4 AS second", (0,)),
            conn.execute("SELECT %s::int4 AS third", (3,)),
        ]
        with planned_failure():
            running.sync()
        print(f"pipeline {running.status.name}")
    for cursor in cursors:
        if cursor.pgresult is None:
            print("no result")
        else:
            show(cursor)
    show_transaction(conn)
    conn.rollback()
    show(conn.execute("SELECT 1 AS after_pipeline"))
    conn.commit()


def check_that_it_works(conn):
    conn.rollback()
    show(conn.execute("SELECT 1 AS works"))
    conn.commit()


def errors(conn):
    for query, values in (
        ("SELECT missing", None),
        ("SELEC 1", None),
        ("SELECT 1/0", None),
        ("SELECT 'x'::int4", None),
        ("SELECT 1 + true", None),
        ("SELECT 32767::int2 + 1::int2", None),
        ("SELECT %s::int4", ("abc",)),
        ("SELECT %s::int4", ()),
    ):
        with planned_failure():
            show(conn.execute(query, values))
        show_transaction(conn)
        check_that_it_works(conn)
    with planned_failure():
        show(psycopg.RawCursor(conn).execute("SELECT $1::int4", binary=True))
    show_transaction(conn)
    check_that_it_works(conn)


def error_in_a_transaction(conn):
    show(conn.execute("SELECT 1 AS good"))
    show_transaction(conn)
    with planned_failure():
        conn.execute("SELECT 1/0")
    show_transaction(conn)
    with planned_failure():
        show(conn.execute("SELECT 2 AS refused"))
    show_transaction(conn)
    conn.rollback()
    show_transaction(conn)
    show(conn.execute("SELECT 3 AS again"))
    show_transaction(conn)
    conn.commit()

    with planned_failure():
        with conn.transaction():
            show(conn.execute("SELECT 1 AS good"))
            show_transaction(conn)
            with planned_failure():
                conn.execute("SELECT 1/0")
            show_transaction(conn)
            conn.execute("SELECT 2 AS refused")
    show_transaction(conn)
    show(conn.execute("SELECT 3 AS again"))
    conn.commit()


def commit(conn):
    show(conn.execute("SELECT 1 AS a"))
    show_transaction(conn)
    conn.commit()
    show_transaction(conn)
    conn.commit()
    show_transaction(conn)
    conn.rollback()
    show_transaction(conn)
    with conn.transaction():
        show(conn.execute("SELECT 2 AS a"))
        show_transaction(conn)
    show_transaction(conn)
    conn.autocommit = True
    show(conn.execute("COMMIT"))
    show(conn.execute("ROLLBACK"))
    show(conn.execute("BEGIN"))
    with planned_failure():
        conn.execute("SELECT 1/0")
    show(conn.execute("COMMIT"))
    show_transaction(conn)
    with planned_failure():
        conn.execute("SELECT 1/0")
    show_transaction(conn)
    trace = start_trace(conn)
    conn.rollback()
    end_trace(conn, trace)
    show_transaction(conn)
    show(conn.execute("SELECT 1 AS after_autocommit_rollback"))
    conn.autocommit = False
    rollback_cases(conn)


def rollback_cases(conn):
    forget("psycopg_rollback")
    show(conn.execute("CREATE TABLE psycopg_rollback (id int4 PRIMARY KEY, label text)"))
    conn.commit()

    show(conn.execute("INSERT INTO psycopg_rollback VALUES (1, 'undone')"))
    show_transaction(conn)
    conn.rollback()
    show_transaction(conn)
    show(conn.execute("SELECT id, label FROM psycopg_rollback ORDER BY id"))
    conn.commit()

    show(conn.execute("INSERT INTO psycopg_rollback VALUES (2, 'undone after error')"))
    with planned_failure():
        conn.execute("SELECT 1/0")
    show_transaction(conn)
    conn.rollback()
    show_transaction(conn)
    show(conn.execute("SELECT id, label FROM psycopg_rollback ORDER BY id"))
    conn.commit()

    with planned_failure():
        with plain_login() as failing:
            show(failing.execute("INSERT INTO psycopg_rollback VALUES (3, 'undone by with')"))
            show_transaction(failing)
            failing.execute("SELECT 1/0")
    print(f"closed {failing.closed}")
    show(conn.execute("SELECT id, label FROM psycopg_rollback ORDER BY id"))
    conn.commit()

    try:
        with plain_login() as aborted:
            show(aborted.execute("INSERT INTO psycopg_rollback VALUES (4, 'undone by python error')"))
            show_transaction(aborted)
            raise RuntimeError("stop")
    except RuntimeError as error:
        print(f"python error {error}")
    print(f"closed {aborted.closed}")
    show(conn.execute("SELECT id, label FROM psycopg_rollback ORDER BY id"))
    conn.commit()

    prepared = login()
    trace = start_trace(prepared)
    show(prepared.execute("SELECT %s::int4 + 1 AS n", (1,), prepare=True))
    prepared.rollback()
    show_transaction(prepared)
    show(prepared.execute("SELECT %s::int4 + 1 AS n", (2,), prepare=True))
    prepared.commit()
    end_trace(prepared, trace)
    prepared.close()

    with conn.cursor("c1") as cursor:
        cursor.execute("VALUES (1), (2)")
        show_columns(cursor)
        show_row(cursor.fetchone())
        show_transaction(conn)
        conn.rollback()
        show_transaction(conn)
    show(conn.execute("SELECT 1 AS after_cursor_rollback"))
    conn.commit()
    with conn.cursor("c1") as cursor:
        cursor.execute("SELECT 2 AS reused_cursor")
        show_columns(cursor)
        show_row(cursor.fetchone())
        conn.commit()

    show(conn.execute("DROP TABLE psycopg_rollback"))
    conn.commit()


TABLE_ROWS = (
    (5, 5000000000, "fifth", False, Decimal("99999999999999999999.5")),
    (2, None, None, None, None),
    (1, 9223372036854775807, "first", True, Decimal("12345.6789")),
    (4, 0, "", True, Decimal("100.00")),
    (3, -9223372036854775808, SPECIAL_TEXT, False, Decimal("-0.000001")),
)


def forget(table):
    with psycopg.connect(host=HOST, port=PORT, user="postgres", dbname="postgres", autocommit=True) as conn:
        conn.execute(f"DROP TABLE IF EXISTS {table}")


def plain_login(**settings):
    conn = login(**settings)
    conn.prepare_threshold = None
    return conn


def show_formatted(cursor):
    result = cursor.pgresult
    print("formats " + " ".join(str(result.fformat(column)) for column in range(result.nfields)))
    show(cursor)


def show_count(cursor):
    show(cursor)
    print(f"rowcount {cursor.rowcount}")


def table_in_form(conn, form, mark, binary):
    print(f"form {form}")
    five = f"(%{mark}, %{mark}, %{mark}, %{mark}, %{mark})"
    read = "SELECT id, big, label, flag, amount FROM psycopg_table ORDER BY id"
    cursor = conn.cursor(binary=binary)
    show(cursor.execute("CREATE TABLE psycopg_table (id int4 PRIMARY KEY, big int8, label text, flag bool, amount numeric)"))
    for row in TABLE_ROWS:
        show_count(cursor.execute(f"INSERT INTO psycopg_table VALUES {five}", row))
    show_formatted(cursor.execute(read))
    show_count(
        cursor.execute(
            f"UPDATE psycopg_table SET amount = amount + %{mark}, label = %{mark} WHERE id >= %{mark}",
            (Decimal("1.5"), "changed", 3),
        )
    )
    show_count(cursor.execute(f"UPDATE psycopg_table SET label = %{mark} WHERE id = %{mark}", ("nobody", 99)))
    show_count(cursor.execute(f"DELETE FROM psycopg_table WHERE flag = %{mark}", (False,)))
    show_formatted(
        cursor.execute(
            f"INSERT INTO psycopg_table VALUES {five} RETURNING id, big, label, flag, amount",
            (6, -1, "sixth", True, Decimal("7.25")),
        )
    )
    show_formatted(cursor.execute(read))
    show(cursor.execute("DROP TABLE psycopg_table"))
    with planned_failure():
        show(cursor.execute("SELECT id FROM psycopg_table"))


def table():
    forget("psycopg_table")
    conn = plain_login(autocommit=True)
    table_in_form(conn, "text", "t", False)
    table_in_form(conn, "binary", "b", True)
    conn.close()


def savepoints():
    forget("psycopg_saved")
    read = "SELECT id, label FROM psycopg_saved ORDER BY id"
    conn = plain_login()
    show(conn.execute("CREATE TABLE psycopg_saved (id int4 PRIMARY KEY, label text)"))
    conn.commit()
    with conn.transaction():
        show(conn.execute("INSERT INTO psycopg_saved VALUES (1, 'kept')"))
        with planned_failure():
            with conn.transaction():
                show(conn.execute("UPDATE psycopg_saved SET label = 'changed' WHERE id = 1"))
                show(conn.execute("INSERT INTO psycopg_saved VALUES (2, 'undone')"))
                conn.execute("INSERT INTO psycopg_saved VALUES (1, 'duplicate')")
        show_transaction(conn)
        show(conn.execute(read))
        with conn.transaction():
            show(conn.execute("INSERT INTO psycopg_saved VALUES (3, 'released')"))
        with conn.transaction():
            with conn.transaction():
                show(conn.execute("INSERT INTO psycopg_saved VALUES (4, 'released and then undone')"))
            show(conn.execute(read))
            raise psycopg.Rollback
        show_transaction(conn)
        show(conn.execute("INSERT INTO psycopg_saved VALUES (5, 'after')"))
    show_transaction(conn)
    show(conn.execute(read))
    show(conn.execute("DROP TABLE psycopg_saved"))
    conn.commit()
    conn.close()


def attempt(conn, step, query):
    try:
        conn.execute(query)
    except psycopg.DatabaseError as error:
        print(f"{step} {error.sqlstate}")
    else:
        print(f"{step} ok")


def lost_snapshot():
    forget("psycopg_lost")
    third = plain_login(autocommit=True)
    show(third.execute("CREATE TABLE psycopg_lost (id int4 PRIMARY KEY, v int4)"))
    show(third.execute("INSERT INTO psycopg_lost VALUES (1, 10), (2, 20)"))
    first = plain_login(autocommit=True)
    second = plain_login(autocommit=True)
    read = "SELECT v FROM psycopg_lost ORDER BY id"
    attempt(first, "begin", "BEGIN ISOLATION LEVEL SERIALIZABLE")
    attempt(first, "savepoint", "SAVEPOINT before_reading")
    attempt(first, "first read", read)
    attempt(second, "second begin", "BEGIN ISOLATION LEVEL SERIALIZABLE")
    attempt(second, "second read", read)
    attempt(first, "first change", "UPDATE psycopg_lost SET v = 11 WHERE id = 1")
    attempt(second, "second change", "UPDATE psycopg_lost SET v = 21 WHERE id = 2")
    attempt(second, "second commit", "COMMIT")
    time.sleep(7)
    attempt(first, "next select", read)
    attempt(first, "rollback to", "ROLLBACK TO SAVEPOINT before_reading")
    attempt(first, "same select again", read)
    attempt(first, "rollback to", "ROLLBACK TO SAVEPOINT before_reading")
    attempt(first, "select 1", "SELECT 1")
    attempt(first, "commit", "COMMIT")
    show(third.execute("SELECT id, v FROM psycopg_lost ORDER BY id"))
    show(third.execute("DROP TABLE psycopg_lost"))
    first.close()
    second.close()
    third.close()


def show_transaction_settings(conn):
    for name in ("transaction_isolation", "transaction_read_only", "transaction_deferrable"):
        show(conn.execute(f"SHOW {name}"))
    show_transaction(conn)
    conn.commit()


def isolation_level(conn):
    print(f"isolation_level {conn.isolation_level}")
    show_transaction_settings(conn)
    for level in psycopg.IsolationLevel:
        conn.isolation_level = level
        print(f"isolation_level {conn.isolation_level.name}")
        show_transaction_settings(conn)
    conn.read_only = True
    conn.deferrable = True
    print(f"read_only {conn.read_only} deferrable {conn.deferrable}")
    show_transaction_settings(conn)
    conn.isolation_level = None
    conn.read_only = None
    conn.deferrable = None
    print(f"read_only {conn.read_only} deferrable {conn.deferrable}")
    show_transaction_settings(conn)


def application_name():
    conn = login(application_name="drivers")
    show_parameter(conn, "application_name")
    show(conn.execute("SHOW application_name"))
    show(conn.execute("SET application_name = 'changed'"))
    show_parameter(conn, "application_name")
    show(conn.execute("SHOW application_name"))
    show(conn.execute("RESET application_name"))
    show_parameter(conn, "application_name")
    conn.commit()
    conn.close()


def show_time_zone(conn):
    show_parameter(conn, "TimeZone")
    print(f"driver time zone {conn.info.timezone}")
    show(conn.execute("SHOW timezone"))


def change_time_zone(conn):
    show_time_zone(conn)
    show(conn.execute("SET TIME ZONE 'America/New_York'"))
    show_time_zone(conn)
    show(conn.execute("RESET timezone"))
    show_time_zone(conn)
    conn.commit()
    conn.close()


def time_zone():
    change_time_zone(login(options="-c TimeZone=Asia/Tokyo"))
    os.environ["PGTZ"] = "Europe/Istanbul"
    conn = login()
    del os.environ["PGTZ"]
    change_time_zone(conn)


def ended_early(started):
    print(f"ended early {'yes' if time.monotonic() - started < 10 else 'no'}")


def cancel(conn):
    timer = threading.Timer(0.5, conn.cancel_safe)
    started = time.monotonic()
    timer.start()
    with planned_failure():
        show(conn.execute("SELECT pg_sleep(30)"))
    timer.join()
    ended_early(started)
    show_transaction(conn)
    conn.rollback()
    show(conn.execute("SELECT 1 AS after_cancel"))
    conn.commit()
    conn.cancel_safe()
    time.sleep(0.5)
    show(conn.execute("SELECT 1 AS after_idle_cancel"))
    conn.commit()


def query_timeout(conn):
    show(conn.execute("SET statement_timeout = 500"))
    conn.commit()
    started = time.monotonic()
    with planned_failure():
        show(conn.execute("SELECT pg_sleep(30)"))
    ended_early(started)
    show_transaction(conn)
    conn.rollback()
    show(conn.execute("SET statement_timeout = 0"))
    show(conn.execute("SELECT pg_sleep(0.6)"))
    conn.commit()


def reconnect(conn):
    show(conn.execute("SET application_name = 'before reconnect'"))
    conn.commit()
    show_parameter(conn, "application_name")
    conn.close()
    print(f"closed {conn.closed}")
    conn = login()
    show_parameter(conn, "application_name")
    show(conn.execute("SHOW application_name"))
    show(conn.execute("SELECT 1 AS after_reconnect"))
    conn.commit()
    conn.close()


def main():
    sys.stdout.reconfigure(line_buffering=True)
    section("connect with trust")
    conn = login()
    connect_with_trust(conn)
    section("connect with a password")
    connect_with_a_password()
    refused_logins()
    section("simple query")
    simple_query(conn)
    section("several statements")
    several_statements(conn)
    section("parameters")
    parameters(conn)
    section("null and empty")
    null_and_empty(conn)
    section("prepared statement")
    prepared_statement(conn)
    section("row limit")
    row_limit(conn)
    section("pipeline")
    pipeline(conn)
    section("errors")
    errors(conn)
    section("error in a transaction")
    error_in_a_transaction(conn)
    section("commit")
    commit(conn)
    section("table")
    table()
    section("savepoints")
    savepoints()
    section("a lost snapshot")
    lost_snapshot()
    section("isolation level")
    isolation_level(conn)
    section("application name")
    application_name()
    section("time zone")
    time_zone()
    section("cancel")
    cancel(conn)
    section("query timeout")
    query_timeout(conn)
    section("reconnect")
    reconnect(conn)
    section("end")


main()

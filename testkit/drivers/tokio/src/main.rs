use std::collections::BTreeMap;
use std::future::poll_fn;
use std::pin::{Pin, pin};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant};

use futures_util::TryStreamExt;
use tokio::task::JoinHandle;
use tokio::time::{sleep, timeout};
use tokio_postgres::error::{DbError, ErrorPosition};
use tokio_postgres::tls::NoTlsStream;
use tokio_postgres::types::{FromSql, ToSql, Type};
use tokio_postgres::{
    AsyncMessage, Client, Column, Config, Connection, Error, IsolationLevel, NoTls, Row, RowStream,
    SimpleQueryMessage, Socket, Statement, ToStatement, Transaction,
};

type Failure = Box<dyn std::error::Error + Send + Sync>;
type Wire = Connection<Socket, NoTlsStream>;
type Reported = BTreeMap<&'static str, String>;

const REPORTED: [&str; 15] = [
    "DateStyle",
    "IntervalStyle",
    "TimeZone",
    "application_name",
    "client_encoding",
    "default_transaction_read_only",
    "in_hot_standby",
    "integer_datetimes",
    "is_superuser",
    "scram_iterations",
    "search_path",
    "server_encoding",
    "server_version",
    "session_authorization",
    "standard_conforming_strings",
];
const PASSWORD: &str = "correct horse";
const SPECIAL: &str = "çğü € 𝄞 'single' \"double\" back\\slash\nnext line";
const SIMPLE_QUERY: &str =
    "SELECT 1 AS one, 'text' AS two, true AS three, 9223372036854775807 AS four";
const FIVE_ROWS: &str = "VALUES (1), (2), (3), (4), (5)";
const FOURTH_ROW_FAILS: &str =
    "VALUES (1), (2), (3), (1 / current_setting('lock_timeout')::int4), (5)";
const FAILING: [&str; 6] = [
    "SELECT missing",
    "SELEC 1",
    "SELECT 1/0",
    "SELECT 'x'::int4",
    "SELECT 1 + true",
    "SELECT 32767::int2 + 1::int2",
];
const CANCEL_AFTER: Duration = Duration::from_millis(500);
const EARLY: Duration = Duration::from_secs(10);

static PORT: OnceLock<String> = OnceLock::new();

struct Server {
    host: String,
    port: u16,
}

impl Server {
    fn config(&self, user: &str) -> Config {
        let mut config = Config::new();
        config
            .host(&self.host)
            .port(self.port)
            .user(user)
            .dbname("postgres");
        config
    }
}

struct Session {
    client: Client,
    parameters: Arc<Mutex<Reported>>,
    notices: Arc<Mutex<Vec<DbError>>>,
    connection: JoinHandle<Result<(), Error>>,
}

impl Session {
    async fn open(config: &Config) -> Result<Session, Error> {
        let (client, mut connection) = config.connect(NoTls).await?;
        let parameters = Arc::new(Mutex::new(reported(&connection)));
        let notices = Arc::new(Mutex::new(Vec::new()));
        let seen_parameters = Arc::clone(&parameters);
        let seen_notices = Arc::clone(&notices);
        let connection = tokio::spawn(async move {
            loop {
                let message = poll_fn(|context| {
                    let message = connection.poll_message(context);
                    *seen_parameters.lock().unwrap() = reported(&connection);
                    message
                })
                .await;
                match message.transpose()? {
                    Some(AsyncMessage::Notice(notice)) => seen_notices.lock().unwrap().push(notice),
                    Some(_) => {}
                    None => return Ok::<(), Error>(()),
                }
            }
        });
        Ok(Session {
            client,
            parameters,
            notices,
            connection,
        })
    }

    fn print_parameter(&self, name: &str) {
        match self.parameters.lock().unwrap().get(name) {
            Some(value) => println!("parameter {name} {}", shown(value)),
            None => println!("parameter {name} <null>"),
        }
    }

    fn print_notices(&self) {
        print_notices(&self.notices);
    }

    async fn close(self) -> Result<(), Failure> {
        let Session {
            client,
            notices,
            connection,
            ..
        } = self;
        drop(client);
        connection.await??;
        print_notices(&notices);
        Ok(())
    }
}

fn reported(connection: &Wire) -> Reported {
    REPORTED
        .iter()
        .filter_map(|name| {
            connection
                .parameter(name)
                .map(|value| (*name, value.to_owned()))
        })
        .collect()
}

fn section(name: &str) {
    println!("== {name}");
}

fn shown(text: &str) -> String {
    text.replace('\\', "\\\\")
        .replace('\n', "\\n")
        .replace('\r', "\\r")
}

fn shown_error(text: &str) -> String {
    let port = PORT.get().expect("the port is set first");
    shown(&text.replace(port.as_str(), "PORT"))
}

fn print_db_error(kind: &str, error: &DbError) {
    println!(
        "{kind} {} {}",
        error.code().code(),
        shown_error(error.message())
    );
    println!("  severity {}", shown_error(error.severity()));
    if let Some(detail) = error.detail() {
        println!("  detail {}", shown_error(detail));
    }
    if let Some(hint) = error.hint() {
        println!("  hint {}", shown_error(hint));
    }
    match error.position() {
        Some(ErrorPosition::Original(position)) => println!("  position {position}"),
        Some(ErrorPosition::Internal { position, query }) => {
            println!("  internal position {position}");
            println!("  internal query {}", shown_error(query));
        }
        None => {}
    }
    let fields = [
        ("context", error.where_()),
        ("schema", error.schema()),
        ("table", error.table()),
        ("column", error.column()),
        ("datatype", error.datatype()),
        ("constraint", error.constraint()),
    ];
    for (name, value) in fields {
        if let Some(value) = value {
            println!("  {name} {}", shown_error(value));
        }
    }
}

fn print_notices(notices: &Mutex<Vec<DbError>>) {
    for notice in notices.lock().unwrap().drain(..) {
        print_db_error("notice", &notice);
    }
}

fn print_server_error(error: Error) -> Result<(), Error> {
    match error.as_db_error() {
        Some(refusal) => {
            print_db_error("error", refusal);
            Ok(())
        }
        None => Err(error),
    }
}

fn print_client_error(error: &Error) {
    let mut text = error.to_string();
    let mut source = std::error::Error::source(error);
    while let Some(cause) = source {
        text = format!("{text}: {cause}");
        source = cause.source();
    }
    println!("error client {}", shown_error(&text));
}

fn report(outcome: Result<(), Error>) -> Result<(), Error> {
    match outcome {
        Ok(()) => Ok(()),
        Err(error) => print_server_error(error),
    }
}

struct Undecoded(Vec<u8>);

impl<'a> FromSql<'a> for Undecoded {
    fn from_sql(_: &Type, raw: &'a [u8]) -> Result<Self, Failure> {
        Ok(Undecoded(raw.to_vec()))
    }

    fn accepts(_: &Type) -> bool {
        true
    }
}

fn value(row: &Row, index: usize) -> Result<String, Error> {
    let text = match *row.columns()[index].type_() {
        Type::BOOL => row
            .try_get::<_, Option<bool>>(index)?
            .map(|value| value.to_string()),
        Type::INT2 => row
            .try_get::<_, Option<i16>>(index)?
            .map(|value| value.to_string()),
        Type::INT4 => row
            .try_get::<_, Option<i32>>(index)?
            .map(|value| value.to_string()),
        Type::INT8 => row
            .try_get::<_, Option<i64>>(index)?
            .map(|value| value.to_string()),
        Type::TEXT | Type::VARCHAR | Type::NAME => row
            .try_get::<_, Option<String>>(index)?
            .map(|value| shown(&value)),
        _ => row
            .try_get::<_, Option<Undecoded>>(index)?
            .map(|Undecoded(bytes)| format!("bytes {bytes:?}")),
    };
    Ok(text.unwrap_or_else(|| "<null>".to_owned()))
}

fn print_parameter_types(statement: &Statement) {
    let names: Vec<&str> = statement.params().iter().map(Type::name).collect();
    println!("parameters {}", names.join(" "));
}

fn print_columns(columns: &[Column]) {
    if columns.is_empty() {
        return;
    }
    let mut line = String::from("columns");
    for column in columns {
        line.push_str(&format!(
            " {}:{}",
            shown(column.name()),
            column.type_().name()
        ));
    }
    println!("{line}");
}

fn print_column_details(columns: &[Column]) {
    for column in columns {
        let table = column
            .table_oid()
            .map_or_else(|| "<none>".to_owned(), |table| table.to_string());
        let attribute = column
            .column_id()
            .map_or_else(|| "<none>".to_owned(), |attribute| attribute.to_string());
        println!(
            "column {} oid {} modifier {} table {table} attribute {attribute}",
            shown(column.name()),
            column.type_().oid(),
            column.type_modifier()
        );
    }
}

fn print_row(row: &Row) -> Result<(), Error> {
    let mut line = String::from("row");
    for index in 0..row.len() {
        line.push_str(" | ");
        line.push_str(&value(row, index)?);
    }
    println!("{line}");
    Ok(())
}

async fn print_rows(mut rows: Pin<&mut RowStream>) -> Result<usize, Error> {
    let mut count = 0;
    while let Some(row) = rows.try_next().await? {
        print_row(&row)?;
        count += 1;
    }
    match rows.rows_affected() {
        Some(affected) => println!("tag {affected}"),
        None => println!("tag <none>"),
    }
    Ok(count)
}

fn print_outcome(outcome: Result<Vec<Row>, Error>) -> Result<(), Error> {
    match outcome {
        Ok(rows) => {
            if let Some(row) = rows.first() {
                print_columns(row.columns());
            }
            for row in &rows {
                print_row(row)?;
            }
            println!("rows {}", rows.len());
            Ok(())
        }
        Err(error) => print_server_error(error),
    }
}

fn refused_by_driver(outcome: Result<Vec<Row>, Error>) -> Result<(), Error> {
    match outcome {
        Err(error) if error.as_db_error().is_none() => {
            print_client_error(&error);
            Ok(())
        }
        outcome => print_outcome(outcome),
    }
}

async fn execute(
    client: &Client,
    statement: &Statement,
    params: &[&(dyn ToSql + Sync)],
) -> Result<(), Error> {
    let values = params.iter().map(|value| *value as &dyn ToSql);
    let rows = pin!(client.query_raw(statement, values).await?);
    print_rows(rows).await?;
    Ok(())
}

async fn query(client: &Client, sql: &str, params: &[&(dyn ToSql + Sync)]) -> Result<(), Error> {
    let statement = client.prepare(sql).await?;
    print_columns(statement.columns());
    execute(client, &statement, params).await
}

async fn run(client: &Client, sql: &str) -> Result<(), Error> {
    report(query(client, sql, &[]).await)
}

async fn simple_messages(client: &Client, sql: &str) -> Result<(), Error> {
    let mut messages = pin!(client.simple_query_raw(sql).await?);
    while let Some(message) = messages.try_next().await? {
        match message {
            SimpleQueryMessage::RowDescription(columns) => {
                let names: Vec<String> =
                    columns.iter().map(|column| shown(column.name())).collect();
                println!("columns {}", names.join(" "));
            }
            SimpleQueryMessage::Row(row) => {
                let mut line = String::from("row");
                for index in 0..row.len() {
                    line.push_str(" | ");
                    line.push_str(
                        &row.try_get(index)?
                            .map_or_else(|| "<null>".to_owned(), shown),
                    );
                }
                println!("{line}");
            }
            SimpleQueryMessage::CommandComplete(rows) => println!("tag {rows}"),
            _ => println!("message unknown"),
        }
    }
    Ok(())
}

async fn simple(client: &Client, sql: &str) -> Result<(), Error> {
    report(simple_messages(client, sql).await)
}

async fn refused(config: &Config) -> Result<(), Failure> {
    match Session::open(config).await {
        Ok(session) => {
            println!("connected");
            session.close().await
        }
        Err(error) => Ok(print_server_error(error)?),
    }
}

async fn connect_with_trust(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    for name in REPORTED {
        session.print_parameter(name);
    }
    println!("closed {}", session.client.is_closed());
    session.close().await
}

async fn connect_with_password(server: &Server) -> Result<(), Failure> {
    let session = Session::open(server.config("scram_user").password(PASSWORD)).await?;
    run(&session.client, "SELECT current_user, session_user").await?;
    session.close().await
}

async fn refused_logins(server: &Server) -> Result<(), Failure> {
    section("wrong password");
    refused(server.config("scram_user").password("wrong horse")).await?;
    section("unknown user");
    refused(&server.config("nobody_here")).await?;
    section("unknown user with a password");
    refused(server.config("scram_nobody").password(PASSWORD)).await?;
    section("unknown database");
    refused(server.config("postgres").dbname("no_such_database")).await
}

async fn simple_query(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    let client = &session.client;
    simple(client, SIMPLE_QUERY).await?;
    let statement = client.prepare(SIMPLE_QUERY).await?;
    print_columns(statement.columns());
    print_column_details(statement.columns());
    report(execute(client, &statement, &[]).await)?;
    drop(statement);
    simple(client, "").await?;
    session.close().await
}

async fn several_statements(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    let client = &session.client;
    simple(client, "SELECT 1 AS a; SELECT 2 AS b; SHOW server_version").await?;
    simple(client, "SELECT 1; SELECT 1/0; SELECT 3").await?;
    simple(client, "SELECT 1").await?;
    session.close().await
}

async fn parameter_queries(client: &Client) -> Result<(), Error> {
    let statement = client
        .prepare("SELECT $1::int2, $2::int4, $3::int8, $4::text, $5::varchar, $6::bool")
        .await?;
    print_parameter_types(&statement);
    print_columns(statement.columns());
    execute(
        client,
        &statement,
        &[&i16::MIN, &i32::MIN, &i64::MIN, &"", &"", &false],
    )
    .await?;
    execute(
        client,
        &statement,
        &[&i16::MAX, &i32::MAX, &i64::MAX, &SPECIAL, &SPECIAL, &true],
    )
    .await
}

async fn parameters(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    report(parameter_queries(&session.client).await)?;
    session.close().await
}

async fn null_and_empty(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    report(
        query(
            &session.client,
            "SELECT $1::text, $2::text, $3::int4, NULL, '', NULL::int4",
            &[&None::<&str>, &"", &None::<i32>],
        )
        .await,
    )?;
    session.close().await
}

async fn prepared_queries(client: &Client) -> Result<(), Error> {
    let statement = client.prepare("SELECT $1::int4, $2::text").await?;
    print_parameter_types(&statement);
    print_columns(statement.columns());
    for run in 1..=8_i32 {
        let text = format!("run {run}");
        execute(client, &statement, &[&(run * 1000), &text]).await?;
    }
    drop(statement);
    let statement = client.prepare("SELECT $1::int8 + 1, $2::bool").await?;
    print_parameter_types(&statement);
    print_columns(statement.columns());
    execute(client, &statement, &[&41_i64, &true]).await
}

async fn prepared_statement(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    report(prepared_queries(&session.client).await)?;
    run(&session.client, "SELECT 1").await?;
    session.close().await
}

async fn portions(transaction: &Transaction<'_>, sql: &str) -> Result<(), Error> {
    let statement = transaction.prepare(sql).await?;
    print_columns(statement.columns());
    let portal = transaction.bind(&statement, &[]).await?;
    loop {
        println!("portion");
        let rows = pin!(transaction.query_portal_raw(&portal, 2).await?);
        if print_rows(rows).await? == 0 {
            return Ok(());
        }
    }
}

async fn row_limit(server: &Server) -> Result<(), Failure> {
    let mut session = Session::open(&server.config("postgres")).await?;
    for sql in [FIVE_ROWS, FOURTH_ROW_FAILS] {
        let transaction = session.client.transaction().await?;
        match portions(&transaction, sql).await {
            Ok(()) => {
                transaction.commit().await?;
                println!("commit done");
            }
            Err(error) => {
                print_server_error(error)?;
                transaction.rollback().await?;
                println!("rollback done");
            }
        }
    }
    run(&session.client, "SELECT 1").await?;
    session.close().await
}

async fn with_value<T>(client: &Client, statement: &T, value: i32) -> Result<Vec<Row>, Error>
where
    T: ?Sized + ToStatement,
{
    client.query(statement, &[&value]).await
}

async fn pipelined(client: &Client) -> Result<(), Error> {
    let (first, second, third) = tokio::join!(
        with_value(client, "SELECT $1::int4 + 1", 1),
        client.query("SELECT 1/0", &[]),
        with_value(client, "SELECT $1::int4 * 3", 3),
    );
    for outcome in [first, second, third] {
        print_outcome(outcome)?;
    }
    run(client, "SELECT 4").await?;
    let statement = client.prepare("SELECT 10 / $1::int4").await?;
    let (first, second, third) = tokio::join!(
        with_value(client, &statement, 2),
        with_value(client, &statement, 0),
        with_value(client, &statement, 5),
    );
    for outcome in [first, second, third] {
        print_outcome(outcome)?;
    }
    run(client, "SELECT 5").await
}

async fn pipeline(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    report(pipelined(&session.client).await)?;
    session.close().await
}

async fn failures(client: &Client) -> Result<(), Error> {
    for sql in FAILING {
        run(client, sql).await?;
        run(client, "SELECT 1").await?;
    }
    print_outcome(
        client
            .query_typed("SELECT $1 + 1", &[(&"2", Type::TEXT)])
            .await,
    )?;
    run(client, "SELECT 1").await?;
    print_outcome(
        client
            .query_typed("SELECT $1::int4, $2::int4", &[(&1_i32, Type::INT4)])
            .await,
    )?;
    run(client, "SELECT 1").await?;
    simple(client, "SELECT $1").await?;
    run(client, "SELECT 1").await?;
    refused_by_driver(client.query("SELECT $1::int4", &[]).await)?;
    run(client, "SELECT 1").await?;
    refused_by_driver(client.query("SELECT $1::int4", &[&"abc"]).await)?;
    run(client, "SELECT 1").await
}

async fn errors(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    failures(&session.client).await?;
    session.close().await
}

async fn error_in_a_transaction(server: &Server) -> Result<(), Failure> {
    let mut session = Session::open(&server.config("postgres")).await?;
    let transaction = session.client.transaction().await?;
    run(transaction.client(), "SELECT 1").await?;
    run(transaction.client(), "SELECT 1/0").await?;
    run(transaction.client(), "SELECT 2").await?;
    transaction.rollback().await?;
    println!("rollback done");
    run(&session.client, "SELECT 3").await?;
    let transaction = session.client.transaction().await?;
    run(transaction.client(), "SELECT 1/0").await?;
    match transaction.commit().await {
        Ok(()) => println!("commit done"),
        Err(error) => print_server_error(error)?,
    }
    session.print_notices();
    run(&session.client, "SELECT 4").await?;
    session.close().await
}

async fn commit(server: &Server) -> Result<(), Failure> {
    let mut session = Session::open(&server.config("postgres")).await?;
    let transaction = session.client.transaction().await?;
    run(transaction.client(), "SELECT 1").await?;
    transaction.commit().await?;
    println!("commit done");
    session.print_notices();
    simple(&session.client, "COMMIT").await?;
    session.print_notices();
    simple(&session.client, "ROLLBACK").await?;
    session.print_notices();
    run(&session.client, "SELECT 2").await?;
    session.close().await
}

async fn show_transaction(client: &Client) -> Result<(), Error> {
    run(client, "SHOW transaction_isolation").await?;
    run(client, "SHOW transaction_read_only").await?;
    run(client, "SHOW transaction_deferrable").await
}

async fn isolation_level(server: &Server) -> Result<(), Failure> {
    let mut session = Session::open(&server.config("postgres")).await?;
    let levels = [
        IsolationLevel::ReadUncommitted,
        IsolationLevel::ReadCommitted,
        IsolationLevel::RepeatableRead,
        IsolationLevel::Serializable,
    ];
    for level in levels {
        let transaction = session
            .client
            .build_transaction()
            .isolation_level(level)
            .start()
            .await?;
        run(transaction.client(), "SHOW transaction_isolation").await?;
        transaction.commit().await?;
    }
    for read_only in [true, false] {
        let transaction = session
            .client
            .build_transaction()
            .read_only(read_only)
            .start()
            .await?;
        show_transaction(transaction.client()).await?;
        transaction.commit().await?;
    }
    for deferrable in [true, false] {
        let transaction = session
            .client
            .build_transaction()
            .isolation_level(IsolationLevel::Serializable)
            .read_only(deferrable)
            .deferrable(deferrable)
            .start()
            .await?;
        show_transaction(transaction.client()).await?;
        transaction.commit().await?;
    }
    show_transaction(&session.client).await?;
    session.print_notices();
    session.close().await
}

async fn show_application_name(session: &Session) -> Result<(), Error> {
    run(&session.client, "SHOW application_name").await?;
    session.print_parameter("application_name");
    Ok(())
}

async fn application_name(server: &Server) -> Result<(), Failure> {
    let session =
        Session::open(server.config("postgres").application_name("tenax-driver")).await?;
    show_application_name(&session).await?;
    simple(&session.client, "SET application_name = 'tenax-changed'").await?;
    show_application_name(&session).await?;
    session.close().await
}

async fn show_time_zone(session: &Session) -> Result<(), Error> {
    run(&session.client, "SHOW TimeZone").await?;
    session.print_parameter("TimeZone");
    Ok(())
}

async fn time_zone(server: &Server) -> Result<(), Failure> {
    let session = Session::open(
        server
            .config("postgres")
            .options("-c TimeZone=Europe/Istanbul"),
    )
    .await?;
    show_time_zone(&session).await?;
    simple(&session.client, "SET TimeZone = 'Europe/Berlin'").await?;
    show_time_zone(&session).await?;
    simple(&session.client, "RESET TimeZone").await?;
    show_time_zone(&session).await?;
    session.close().await
}

fn print_ended_early(started: Instant) {
    let answer = if started.elapsed() < EARLY {
        "yes"
    } else {
        "no"
    };
    println!("ended early {answer}");
}

async fn cancelled(client: &Client) -> Result<(), Error> {
    let token = client.cancel_token();
    let started = Instant::now();
    let (outcome, cancel) = tokio::join!(client.query("SELECT pg_sleep(30)", &[]), async {
        sleep(CANCEL_AFTER).await;
        token.cancel_query(NoTls).await
    });
    cancel?;
    print_outcome(outcome)?;
    print_ended_early(started);
    run(client, "SELECT 1").await?;
    token.cancel_query(NoTls).await?;
    sleep(CANCEL_AFTER).await;
    run(client, "SELECT 2").await
}

async fn cancel(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    cancelled(&session.client).await?;
    session.close().await
}

async fn timed_out(client: &Client) -> Result<(), Error> {
    simple(client, "SET statement_timeout = 500").await?;
    run(client, "SHOW statement_timeout").await?;
    let started = Instant::now();
    run(client, "SELECT pg_sleep(30)").await?;
    print_ended_early(started);
    simple(client, "SET statement_timeout = 0").await?;
    run(client, "SHOW statement_timeout").await?;
    let token = client.cancel_token();
    let started = Instant::now();
    let mut sleeping = pin!(client.query("SELECT pg_sleep(30)", &[]));
    let waited = timeout(CANCEL_AFTER, sleeping.as_mut()).await;
    match waited {
        Ok(outcome) => print_outcome(outcome)?,
        Err(elapsed) => {
            println!("error client {elapsed}");
            token.cancel_query(NoTls).await?;
            print_outcome(sleeping.await)?;
        }
    }
    print_ended_early(started);
    run(client, "SELECT pg_sleep(0.6)").await
}

async fn query_timeout(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    timed_out(&session.client).await?;
    session.close().await
}

async fn reconnect(server: &Server) -> Result<(), Failure> {
    let session = Session::open(&server.config("postgres")).await?;
    simple(&session.client, "SET statement_timeout = 4321").await?;
    run(&session.client, "SHOW statement_timeout").await?;
    println!("closed {}", session.client.is_closed());
    session.close().await?;
    println!("connection ended");
    let session = Session::open(&server.config("postgres")).await?;
    run(&session.client, "SHOW statement_timeout").await?;
    run(&session.client, "SELECT 1").await?;
    println!("closed {}", session.client.is_closed());
    session.close().await?;
    println!("connection ended");
    Ok(())
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Failure> {
    let arguments: Vec<String> = std::env::args().collect();
    let [_, host, port] = arguments.as_slice() else {
        return Err("usage: tokio-postgres-driver HOST PORT".into());
    };
    PORT.get_or_init(|| port.clone());
    let server = Server {
        host: host.clone(),
        port: port.parse()?,
    };
    section("connect with trust");
    connect_with_trust(&server).await?;
    section("connect with a password");
    connect_with_password(&server).await?;
    refused_logins(&server).await?;
    section("simple query");
    simple_query(&server).await?;
    section("several statements");
    several_statements(&server).await?;
    section("parameters");
    parameters(&server).await?;
    section("null and empty");
    null_and_empty(&server).await?;
    section("prepared statement");
    prepared_statement(&server).await?;
    section("row limit");
    row_limit(&server).await?;
    section("pipeline");
    pipeline(&server).await?;
    section("errors");
    errors(&server).await?;
    section("error in a transaction");
    error_in_a_transaction(&server).await?;
    section("commit");
    commit(&server).await?;
    section("isolation level");
    isolation_level(&server).await?;
    section("application name");
    application_name(&server).await?;
    section("time zone");
    time_zone(&server).await?;
    section("cancel");
    cancel(&server).await?;
    section("query timeout");
    query_timeout(&server).await?;
    section("reconnect");
    reconnect(&server).await?;
    section("end");
    Ok(())
}

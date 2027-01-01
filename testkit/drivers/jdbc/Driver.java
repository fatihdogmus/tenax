import java.io.FileDescriptor;
import java.io.FileOutputStream;
import java.io.PrintStream;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.sql.SQLWarning;
import java.sql.Savepoint;
import java.sql.Statement;
import java.sql.Types;
import java.time.Duration;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Properties;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.atomic.AtomicReference;
import org.postgresql.PGConnection;
import org.postgresql.PGResultSetMetaData;
import org.postgresql.PGStatement;
import org.postgresql.core.BaseConnection;
import org.postgresql.util.PSQLException;
import org.postgresql.util.PSQLWarning;
import org.postgresql.util.ServerErrorMessage;

public final class Driver {
    private static final String PASSWORD = "correct horse";
    private static final String SPECIAL = "çğü € 𝄞 'single' \"double\" back\\slash\nnext line";
    private static final String SIMPLE_QUERY =
            "SELECT 1 AS one, 'text' AS two, true AS three, 9223372036854775807 AS four";
    private static final String FIVE_ROWS = "VALUES (1), (2), (3), (4), (5)";
    private static final String FOURTH_ROW_FAILS =
            "VALUES (1), (2), (3), (1 / current_setting('lock_timeout')::int4), (5)";
    private static final Duration CANCEL_AFTER = Duration.ofMillis(500);
    private static final Duration EARLY = Duration.ofSeconds(10);
    private static final Duration RENEWAL = Duration.ofSeconds(7);
    private static final String TABLE_ROWS =
            "SELECT id, big, label, flag, amount FROM jdbc_table ORDER BY id";
    private static final String SAVED_ROWS = "SELECT id, label FROM jdbc_saved ORDER BY id";
    private static final String LOST_ROWS = "SELECT v FROM jdbc_lost ORDER BY id";

    private final PrintStream out =
            new PrintStream(new FileOutputStream(FileDescriptor.out), true, StandardCharsets.UTF_8);
    private final String host;
    private final String port;

    private Driver(String host, String port) {
        this.host = host;
        this.port = port;
    }

    public static void main(String[] arguments) throws Exception {
        new Driver(arguments[0], arguments[1]).everything();
    }

    private void everything() throws Exception {
        section("connect with trust");
        connectWithTrust();
        section("connect with a password");
        connectWithPassword();
        refusedLogins();
        section("simple query");
        simpleQuery();
        section("several statements");
        severalStatements();
        section("parameters");
        parameters();
        section("null and empty");
        nullAndEmpty();
        section("prepared statement");
        preparedStatement();
        section("row limit");
        rowLimit();
        section("pipeline");
        pipeline();
        section("errors");
        errors();
        section("error in a transaction");
        errorInATransaction();
        section("commit");
        commit();
        section("table");
        table();
        section("savepoints");
        savepoints();
        section("a lost snapshot");
        lostSnapshot();
        section("isolation level");
        isolationLevel();
        section("application name");
        applicationName();
        section("time zone");
        timeZone();
        section("cancel");
        cancel();
        section("query timeout");
        queryTimeout();
        section("reconnect");
        reconnect();
        section("metadata");
        metadata();
        section("end");
    }

    private void connectWithTrust() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            DatabaseMetaData database = connection.getMetaData();
            line("product " + database.getDatabaseProductName());
            line("version " + database.getDatabaseProductVersion());
            new TreeMap<>(connection.unwrap(PGConnection.class).getParameterStatuses())
                    .forEach((name, value) -> line("parameter " + name + " " + escaped(value)));
            transactionState(connection);
            connectionWarnings(connection);
        }
    }

    private void connectWithPassword() throws SQLException {
        try (Connection connection = open(user("scram_user", "password", PASSWORD));
                Statement statement = connection.createStatement()) {
            try (ResultSet rows = statement.executeQuery("SELECT current_user, session_user")) {
                detailedRows(rows);
            }
            warnings(statement.getWarnings());
            connectionWarnings(connection);
        }
    }

    private void refusedLogins() throws SQLException {
        section("wrong password");
        refused("postgres", user("scram_user", "password", "wrong horse"));
        section("unknown user");
        refused("postgres", user("nobody_here"));
        section("unknown user with a password");
        refused("postgres", user("scram_nobody", "password", PASSWORD));
        section("unknown database");
        refused("no_such_database", user("postgres"));
    }

    private void refused(String database, Properties properties) throws SQLException {
        try {
            open(database, properties).close();
            line("connected");
        } catch (SQLException failure) {
            serverError(failure);
        }
    }

    private void simpleQuery() throws SQLException {
        try (Connection connection = openAsPostgres();
                Statement statement = connection.createStatement()) {
            try (ResultSet rows = statement.executeQuery(SIMPLE_QUERY)) {
                describe(rows.getMetaData());
                detailedRows(rows);
            }
            warnings(statement.getWarnings());
            run(connection, "");
            connectionWarnings(connection);
        }
    }

    private void severalStatements() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            run(connection, "SELECT 1 AS a; SELECT 2 AS b; SHOW server_version");
            run(connection, "SELECT 1; SELECT 1/0; SELECT 3");
            run(connection, "SELECT 1");
        }
    }

    private void parameters() throws SQLException {
        parameterQueries("default", user("postgres"));
        parameterQueries("binaryTransfer=false", user("postgres", "binaryTransfer", "false"));
        parameterQueries("preferQueryMode=simple", user("postgres", "preferQueryMode", "simple"));
    }

    private void parameterQueries(String mode, Properties properties) throws SQLException {
        line("mode " + mode);
        try (Connection connection = open(properties)) {
            try (PreparedStatement statement = connection.prepareStatement(
                    "SELECT ?::int2, ?::int4, ?::int8, ?::text, ?::varchar, ?::bool")) {
                bind(statement, Short.MIN_VALUE, Integer.MIN_VALUE, Long.MIN_VALUE, "", false);
                execute(statement);
                bind(statement, Short.MAX_VALUE, Integer.MAX_VALUE, Long.MAX_VALUE, SPECIAL, true);
                execute(statement);
            }
            try (PreparedStatement statement = connection.prepareStatement("SELECT ?, ?")) {
                statement.setInt(1, 42);
                statement.setString(2, SPECIAL);
                execute(statement);
            }
        }
    }

    private static void bind(PreparedStatement statement, short small, int medium, long large,
            String text, boolean flag) throws SQLException {
        statement.setShort(1, small);
        statement.setInt(2, medium);
        statement.setLong(3, large);
        statement.setString(4, text);
        statement.setString(5, text);
        statement.setBoolean(6, flag);
    }

    private void nullAndEmpty() throws SQLException {
        try (Connection connection = openAsPostgres();
                PreparedStatement statement = connection.prepareStatement(
                        "SELECT ?::text, ?::text, ?::int4, NULL, '', NULL::int4")) {
            statement.setNull(1, Types.VARCHAR);
            statement.setString(2, "");
            statement.setNull(3, Types.INTEGER);
            execute(statement);
            statement.setString(1, null);
            statement.setObject(3, null);
            execute(statement);
            connectionWarnings(connection);
        }
    }

    private void preparedStatement() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            try (PreparedStatement statement =
                    connection.prepareStatement("SELECT ?::int4, ?::text")) {
                PGStatement server = statement.unwrap(PGStatement.class);
                for (int run = 1; run <= 8; run++) {
                    statement.setInt(1, run * 1000);
                    statement.setString(2, "run " + run);
                    executeShowingFormats(statement);
                    line("use server prepare " + server.isUseServerPrepare());
                }
            }
            try (PreparedStatement statement =
                    connection.prepareStatement("SELECT ?::int8 + 1, ?::bool")) {
                statement.setLong(1, 41);
                statement.setBoolean(2, true);
                executeShowingFormats(statement);
                line("use server prepare "
                        + statement.unwrap(PGStatement.class).isUseServerPrepare());
            }
            run(connection, "SELECT 1");
        }
    }

    private void executeShowingFormats(PreparedStatement statement) throws SQLException {
        try (ResultSet rows = statement.executeQuery()) {
            PGResultSetMetaData columns = rows.getMetaData().unwrap(PGResultSetMetaData.class);
            StringBuilder formats = new StringBuilder("formats");
            for (int column = 1; column <= rows.getMetaData().getColumnCount(); column++) {
                formats.append(' ').append(columns.getFormat(column));
            }
            line(formats.toString());
            detailedRows(rows);
        } catch (SQLException failure) {
            serverError(failure);
        }
        warnings(statement.getWarnings());
    }

    private void rowLimit() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            connection.setAutoCommit(false);
            limited(connection, FIVE_ROWS, 2, 0);
            limited(connection, FIVE_ROWS, 2, 3);
            connection.commit();
            limited(connection, FOURTH_ROW_FAILS, 2, 0);
            connection.rollback();
            limited(connection, FOURTH_ROW_FAILS, 2, 3);
            connection.commit();
            connection.setAutoCommit(true);
            limited(connection, FIVE_ROWS, 0, 3);
            limited(connection, FOURTH_ROW_FAILS, 0, 3);
            run(connection, "SELECT 1");
            connectionWarnings(connection);
        }
    }

    private void limited(Connection connection, String sql, int fetchSize, int maxRows)
            throws SQLException {
        line("fetch size " + fetchSize + " max rows " + maxRows);
        try (Statement statement = connection.createStatement()) {
            statement.setFetchSize(fetchSize);
            statement.setMaxRows(maxRows);
            try {
                resultSet(statement.executeQuery(sql));
            } catch (SQLException failure) {
                serverError(failure);
            }
            warnings(statement.getWarnings());
        }
        transactionState(connection);
    }

    private void pipeline() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            try (Statement statement = connection.createStatement()) {
                statement.addBatch("SET application_name = 'batch one'");
                statement.addBatch("SET statement_timeout = 10000");
                statement.addBatch("SET lock_timeout = 0");
                batch(statement);
            }
            run(connection, "SHOW application_name");
            run(connection, "SHOW statement_timeout");
            try (Statement statement = connection.createStatement()) {
                statement.addBatch("SET application_name = 'batch two'");
                statement.addBatch("SET statement_timeout = 'abc'");
                statement.addBatch("SET application_name = 'batch three'");
                batch(statement);
            }
            run(connection, "SHOW application_name");
            run(connection, "SELECT 1");
            try (PreparedStatement statement =
                    connection.prepareStatement("SELECT set_config(?, ?, false)")) {
                statement.setString(1, "application_name");
                statement.setString(2, "from set_config");
                statement.addBatch();
                statement.setString(1, "statement_timeout");
                statement.setString(2, "20000");
                statement.addBatch();
                batch(statement);
            }
            run(connection, "SHOW application_name");
            run(connection, "SHOW statement_timeout");
            connectionWarnings(connection);
        }
    }

    private void batch(Statement statement) throws SQLException {
        try {
            line("update counts " + Arrays.toString(statement.executeBatch()));
        } catch (BatchUpdateException failure) {
            line("update counts " + Arrays.toString(failure.getUpdateCounts()));
            for (SQLException next = failure; next != null; next = next.getNextException()) {
                error(next);
            }
        } catch (SQLException failure) {
            error(failure);
        }
        warnings(statement.getWarnings());
    }

    private void errors() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            for (String sql : List.of("SELECT missing", "SELEC 1", "SELECT 1/0",
                    "SELECT 'x'::int4", "SELECT 1 + true", "SELECT 32767::int2 + 1::int2")) {
                run(connection, sql);
                run(connection, "SELECT 1");
            }
            try (PreparedStatement statement = connection.prepareStatement("SELECT ? + 1")) {
                statement.setString(1, "2");
                execute(statement);
            }
            run(connection, "SELECT 1");
            try (PreparedStatement statement =
                    connection.prepareStatement("SELECT ?::int4, ?::int4")) {
                statement.setInt(1, 1);
                refusedByDriver(statement);
                try {
                    statement.setInt(3, 3);
                } catch (SQLException failure) {
                    error(failure);
                }
            }
            run(connection, "SELECT 1");
            connectionWarnings(connection);
        }
    }

    private void refusedByDriver(PreparedStatement statement) throws SQLException {
        try (ResultSet rows = statement.executeQuery()) {
            detailedRows(rows);
        } catch (SQLException failure) {
            error(failure);
        }
    }

    private void errorInATransaction() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            connection.setAutoCommit(false);
            step(connection, "SELECT 1");
            step(connection, "SELECT 1/0");
            step(connection, "SELECT 2");
            connection.rollback();
            line("rollback done");
            transactionState(connection);
            step(connection, "SELECT 3");
            commit(connection);
            step(connection, "SELECT 1/0");
            line("isValid " + connection.isValid(5));
            commit(connection);
            step(connection, "SELECT 4");
            commit(connection);
        }
    }

    private void step(Connection connection, String sql) throws SQLException {
        run(connection, sql);
        transactionState(connection);
    }

    private void commit(Connection connection) throws SQLException {
        try {
            connection.commit();
            line("commit done");
        } catch (SQLException failure) {
            error(failure);
        }
        connectionWarnings(connection);
        transactionState(connection);
    }

    private void rollback(Connection connection) throws SQLException {
        try {
            connection.rollback();
            line("rollback done");
        } catch (SQLException failure) {
            error(failure);
        }
        connectionWarnings(connection);
        transactionState(connection);
    }

    private void commit() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            connection.setAutoCommit(false);
            transactionState(connection);
            step(connection, "SELECT 1");
            commit(connection);
            commit(connection);
            rollback(connection);
            step(connection, "SELECT 1/0");
            commit(connection);
            connection.setAutoCommit(true);
            step(connection, "COMMIT");
            step(connection, "ROLLBACK");
            commit(connection);
            rollback(connection);
            run(connection, "SELECT 2");
        }
    }

    private void table() throws SQLException {
        forget("jdbc_table");
        tableInForm("text", "binaryTransfer", "false");
        tableInForm("binary", "prepareThreshold", "-1");
    }

    private void tableInForm(String form, String setting, String value) throws SQLException {
        line("form " + form);
        try (Connection connection = openAsPostgres(setting, value)) {
            run(connection, "CREATE TABLE jdbc_table "
                    + "(id int4 PRIMARY KEY, big int8, label text, flag bool, amount numeric)");
            try (PreparedStatement statement =
                    connection.prepareStatement("INSERT INTO jdbc_table VALUES (?, ?, ?, ?, ?)")) {
                insertRow(statement, 5, 5000000000L, "fifth", false, "99999999999999999999.5");
                insertRow(statement, 2, null, null, null, null);
                insertRow(statement, 1, Long.MAX_VALUE, "first", true, "12345.6789");
                insertRow(statement, 4, 0L, "", true, "100.00");
                insertRow(statement, 3, Long.MIN_VALUE, SPECIAL, false, "-0.000001");
            }
            tableRows(connection, TABLE_ROWS);
            try (PreparedStatement statement = connection.prepareStatement(
                    "UPDATE jdbc_table SET amount = amount + ?, label = ? WHERE id >= ?")) {
                statement.setBigDecimal(1, new BigDecimal("1.5"));
                statement.setString(2, "changed");
                statement.setInt(3, 3);
                count(statement);
            }
            try (PreparedStatement statement =
                    connection.prepareStatement("UPDATE jdbc_table SET label = ? WHERE id = ?")) {
                statement.setString(1, "nobody");
                statement.setInt(2, 99);
                count(statement);
            }
            try (PreparedStatement statement =
                    connection.prepareStatement("DELETE FROM jdbc_table WHERE flag = ?")) {
                statement.setBoolean(1, false);
                count(statement);
            }
            try (PreparedStatement statement = connection.prepareStatement(
                    "INSERT INTO jdbc_table VALUES (?, ?, ?, ?, ?) "
                            + "RETURNING id, big, label, flag, amount")) {
                bindRow(statement, 6, -1L, "sixth", true, "7.25");
                try (ResultSet rows = statement.executeQuery()) {
                    formattedRows(rows);
                } catch (SQLException failure) {
                    serverError(failure);
                }
                warnings(statement.getWarnings());
            }
            tableRows(connection, TABLE_ROWS);
            run(connection, "DROP TABLE jdbc_table");
            tableRows(connection, "SELECT id FROM jdbc_table");
            connectionWarnings(connection);
        }
    }

    private static void bindRow(PreparedStatement statement, int id, Long big, String label,
            Boolean flag, String amount) throws SQLException {
        statement.setInt(1, id);
        statement.setObject(2, big, Types.BIGINT);
        statement.setObject(3, label, Types.VARCHAR);
        statement.setObject(4, flag, Types.BOOLEAN);
        statement.setObject(5, amount == null ? null : new BigDecimal(amount), Types.NUMERIC);
    }

    private void insertRow(PreparedStatement statement, int id, Long big, String label,
            Boolean flag, String amount) throws SQLException {
        bindRow(statement, id, big, label, flag, amount);
        count(statement);
    }

    private void count(PreparedStatement statement) throws SQLException {
        try {
            line("count " + statement.executeUpdate());
        } catch (SQLException failure) {
            serverError(failure);
        }
        warnings(statement.getWarnings());
    }

    private void tableRows(Connection connection, String sql) throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            try (ResultSet rows = statement.executeQuery()) {
                formattedRows(rows);
            } catch (SQLException failure) {
                serverError(failure);
            }
            warnings(statement.getWarnings());
        }
    }

    private void formattedRows(ResultSet rows) throws SQLException {
        ResultSetMetaData columns = rows.getMetaData();
        PGResultSetMetaData known = columns.unwrap(PGResultSetMetaData.class);
        StringBuilder names = new StringBuilder("columns");
        StringBuilder formats = new StringBuilder("formats");
        for (int column = 1; column <= columns.getColumnCount(); column++) {
            names.append(' ').append(columns.getColumnLabel(column));
            formats.append(' ').append(known.getFormat(column));
        }
        line(names.toString());
        line(formats.toString());
        while (rows.next()) {
            row(rows);
            objects(rows);
        }
        warnings(rows.getWarnings());
    }

    private void savepoints() throws SQLException {
        forget("jdbc_saved");
        savepointsWith("always");
        savepointsWith("conservative");
    }

    private void savepointsWith(String autosave) throws SQLException {
        line("autosave " + autosave);
        try (Connection connection = openAsPostgres("autosave", autosave)) {
            run(connection, "CREATE TABLE jdbc_saved (id int4 PRIMARY KEY, label text)");
            connection.setAutoCommit(false);
            step(connection, "INSERT INTO jdbc_saved VALUES (1, 'before the error')");
            step(connection, "INSERT INTO jdbc_saved VALUES (2, 'undone'), (1, 'duplicate')");
            step(connection, "INSERT INTO jdbc_saved VALUES (3, 'after the error')");
            tableRows(connection, SAVED_ROWS);
            commit(connection);
            tableRows(connection, SAVED_ROWS);
            commit(connection);

            Savepoint outer = connection.setSavepoint();
            step(connection, "INSERT INTO jdbc_saved VALUES (4, 'undone')");
            Savepoint inner = connection.setSavepoint("inner_point");
            step(connection, "INSERT INTO jdbc_saved VALUES (5, 'released and then undone')");
            connection.releaseSavepoint(inner);
            step(connection, "INSERT INTO jdbc_saved VALUES (4, 'duplicate')");
            attempt("rollback to", () -> connection.rollback(outer));
            transactionState(connection);
            step(connection, "INSERT INTO jdbc_saved VALUES (6, 'after the savepoint')");
            commit(connection);
            tableRows(connection, SAVED_ROWS);
            commit(connection);
            connection.setAutoCommit(true);
            run(connection, "DROP TABLE jdbc_saved");
            connectionWarnings(connection);
        }
    }

    private void lostSnapshot() throws Exception {
        forget("jdbc_lost");
        try (Connection third = openAsPostgres()) {
            run(third, "CREATE TABLE jdbc_lost (id int4 PRIMARY KEY, v int4)");
            run(third, "INSERT INTO jdbc_lost VALUES (1, 10), (2, 20)");
            try (Connection first = openAsPostgres();
                    Connection second = openAsPostgres();
                    Statement firstStatement = first.createStatement();
                    Statement secondStatement = second.createStatement()) {
                for (Connection connection : List.of(first, second)) {
                    connection.setTransactionIsolation(Connection.TRANSACTION_SERIALIZABLE);
                    connection.setAutoCommit(false);
                }
                Savepoint beforeReading = first.setSavepoint("before_reading");
                attempt("first read", () -> firstStatement.executeQuery(LOST_ROWS).close());
                attempt("second read", () -> secondStatement.executeQuery(LOST_ROWS).close());
                attempt("first change", () -> firstStatement.executeUpdate(
                        "UPDATE jdbc_lost SET v = 11 WHERE id = 1"));
                attempt("second change", () -> secondStatement.executeUpdate(
                        "UPDATE jdbc_lost SET v = 21 WHERE id = 2"));
                attempt("second commit", second::commit);
                Thread.sleep(RENEWAL);
                attempt("next select", () -> firstStatement.executeQuery(LOST_ROWS).close());
                attempt("rollback to", () -> first.rollback(beforeReading));
                attempt("same select again", () -> firstStatement.executeQuery(LOST_ROWS).close());
                attempt("rollback to", () -> first.rollback(beforeReading));
                attempt("select 1", () -> firstStatement.executeQuery("SELECT 1").close());
                attempt("commit", first::commit);
            }
            tableRows(third, "SELECT id, v FROM jdbc_lost ORDER BY id");
            run(third, "DROP TABLE jdbc_lost");
        }
    }

    private interface Action {
        void run() throws SQLException;
    }

    private void attempt(String step, Action action) {
        try {
            action.run();
            line(step + " ok");
        } catch (SQLException failure) {
            line(step + " " + failure.getSQLState());
        }
    }

    private void forget(String table) throws SQLException {
        try (Connection connection = openAsPostgres();
                Statement statement = connection.createStatement()) {
            statement.execute("DROP TABLE IF EXISTS " + table);
        }
    }

    private void isolationLevel() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            isolation(connection);
            for (int level : new int[] {
                    Connection.TRANSACTION_READ_UNCOMMITTED,
                    Connection.TRANSACTION_READ_COMMITTED,
                    Connection.TRANSACTION_REPEATABLE_READ,
                    Connection.TRANSACTION_SERIALIZABLE}) {
                setIsolation(connection, level);
                isolation(connection);
            }
            setIsolation(connection, Connection.TRANSACTION_NONE);
            connection.setAutoCommit(false);
            step(connection, "SHOW transaction_isolation");
            isolation(connection);
            setIsolation(connection, Connection.TRANSACTION_READ_COMMITTED);
            setReadOnly(connection, true);
            rollback(connection);
            setIsolation(connection, Connection.TRANSACTION_READ_COMMITTED);
            setReadOnly(connection, true);
            step(connection, "SHOW transaction_read_only");
            step(connection, "SHOW transaction_isolation");
            commit(connection);
            connection.setAutoCommit(true);
            run(connection, "SHOW transaction_read_only");
            setReadOnly(connection, false);
            line("schema " + connection.getSchema());
            connection.setSchema("pg_catalog");
            line("schema " + connection.getSchema());
            run(connection, "SHOW search_path");
            connection.setSchema("public");
            line("schema " + connection.getSchema());
            line("catalog " + connection.getCatalog());
            connectionWarnings(connection);
        }
    }

    private void isolation(Connection connection) throws SQLException {
        line("isolation " + connection.getTransactionIsolation());
    }

    private void setIsolation(Connection connection, int level) throws SQLException {
        try {
            connection.setTransactionIsolation(level);
        } catch (SQLException failure) {
            error(failure);
        }
    }

    private void setReadOnly(Connection connection, boolean readOnly) throws SQLException {
        try {
            connection.setReadOnly(readOnly);
        } catch (SQLException failure) {
            error(failure);
        }
        line("read only " + connection.isReadOnly());
    }

    private void applicationName() throws SQLException {
        try (Connection connection = openAsPostgres("ApplicationName", "tenax-driver")) {
            showApplicationName(connection);
            connection.setClientInfo("ApplicationName", "tenax-changed");
            showApplicationName(connection);
            Properties information = connection.getClientInfo();
            for (String name : new TreeSet<>(information.stringPropertyNames())) {
                line("client info " + name + "=" + escaped(information.getProperty(name)));
            }
            connection.setClientInfo("NoSuchProperty", "value");
            connectionWarnings(connection);
        }
    }

    private void showApplicationName(Connection connection) throws SQLException {
        run(connection, "SHOW application_name");
        line("client info " + escaped(connection.getClientInfo("ApplicationName")));
        parameterStatus(connection, "application_name");
    }

    private void timeZone() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            showTimeZone(connection);
            run(connection, "SET TimeZone = 'Europe/Berlin'");
            showTimeZone(connection);
            run(connection, "RESET TimeZone");
            showTimeZone(connection);
        }
    }

    private void showTimeZone(Connection connection) throws SQLException {
        run(connection, "SHOW TimeZone");
        parameterStatus(connection, "TimeZone");
    }

    private void parameterStatus(Connection connection, String name) throws SQLException {
        String value = connection.unwrap(PGConnection.class).getParameterStatus(name);
        line("parameter " + name + " " + escaped(value));
    }

    private void cancel() throws Exception {
        try (Connection connection = openAsPostgres();
                Statement statement = connection.createStatement()) {
            AtomicReference<Exception> surprise = new AtomicReference<>();
            Thread canceller = Thread.ofPlatform().start(() -> {
                try {
                    Thread.sleep(CANCEL_AFTER);
                    statement.cancel();
                } catch (InterruptedException | SQLException failure) {
                    surprise.set(failure);
                }
            });
            timed(statement, "SELECT pg_sleep(30)");
            canceller.join();
            if (surprise.get() != null) {
                throw surprise.get();
            }
            run(connection, "SELECT 1");
            statement.cancel();
            connection.unwrap(PGConnection.class).cancelQuery();
            Thread.sleep(CANCEL_AFTER);
            run(connection, "SELECT 2");
            connectionWarnings(connection);
        }
    }

    private void queryTimeout() throws SQLException {
        try (Connection connection = openAsPostgres();
                Statement statement = connection.createStatement()) {
            statement.setQueryTimeout(1);
            line("query timeout " + statement.getQueryTimeout());
            timed(statement, "SELECT pg_sleep(30)");
            statement.setQueryTimeout(0);
            line("query timeout " + statement.getQueryTimeout());
            sleeping(statement, "SELECT pg_sleep(0.6)");
            run(connection, "SELECT 1");
        }
        try (Connection connection = openAsPostgres("options", "-c statement_timeout=500");
                Statement statement = connection.createStatement()) {
            run(connection, "SHOW statement_timeout");
            timed(statement, "SELECT pg_sleep(30)");
            run(connection, "SET statement_timeout = 0");
            run(connection, "SHOW statement_timeout");
            sleeping(statement, "SELECT pg_sleep(0.6)");
        }
    }

    private void timed(Statement statement, String sql) throws SQLException {
        long started = System.nanoTime();
        sleeping(statement, sql);
        boolean early = System.nanoTime() - started < EARLY.toNanos();
        line("ended early " + (early ? "yes" : "no"));
    }

    private void sleeping(Statement statement, String sql) throws SQLException {
        try (ResultSet rows = statement.executeQuery(sql)) {
            line("columns " + rows.getMetaData().getColumnLabel(1));
            while (rows.next()) {
                row(rows);
            }
        } catch (SQLException failure) {
            serverError(failure);
        }
        warnings(statement.getWarnings());
    }

    private void reconnect() throws SQLException {
        Connection connection = openAsPostgres();
        run(connection, "SET statement_timeout = 4321");
        run(connection, "SHOW statement_timeout");
        health(connection);
        connection.close();
        health(connection);
        use(connection);
        connection = openAsPostgres();
        run(connection, "SHOW statement_timeout");
        run(connection, "SELECT 1");
        health(connection);
        connection.abort(Runnable::run);
        health(connection);
        use(connection);
    }

    private void metadata() throws SQLException {
        try (Connection connection = openAsPostgres()) {
            new DriverMetadata(this).run(connection);
        }
    }

    private void health(Connection connection) throws SQLException {
        line("isValid " + connection.isValid(5));
        line("isClosed " + connection.isClosed());
    }

    private void use(Connection connection) throws SQLException {
        try {
            connection.createStatement().close();
            line("usable");
        } catch (SQLException failure) {
            error(failure);
        }
    }

    private static Properties user(String name, String... settings) {
        Properties properties = new Properties();
        properties.setProperty("user", name);
        for (int index = 0; index < settings.length; index += 2) {
            properties.setProperty(settings[index], settings[index + 1]);
        }
        return properties;
    }

    private Connection openAsPostgres(String... settings) throws SQLException {
        return open(user("postgres", settings));
    }

    private Connection open(Properties properties) throws SQLException {
        return open("postgres", properties);
    }

    private Connection open(String database, Properties properties) throws SQLException {
        return DriverManager.getConnection(
                "jdbc:postgresql://" + host + ":" + port + "/" + database, properties);
    }

    private void run(Connection connection, String sql) throws SQLException {
        try (Statement statement = connection.createStatement()) {
            try {
                results(statement, statement.execute(sql));
            } catch (SQLException failure) {
                serverError(failure);
            }
            warnings(statement.getWarnings());
        }
    }

    private void results(Statement statement, boolean startsWithRows) throws SQLException {
        boolean hasRows = startsWithRows;
        while (true) {
            if (hasRows) {
                resultSet(statement.getResultSet());
            } else {
                int count = statement.getUpdateCount();
                if (count == -1) {
                    return;
                }
                line("tag " + count);
            }
            hasRows = statement.getMoreResults();
        }
    }

    private void execute(PreparedStatement statement) throws SQLException {
        try (ResultSet rows = statement.executeQuery()) {
            detailedRows(rows);
        } catch (SQLException failure) {
            serverError(failure);
        }
        warnings(statement.getWarnings());
    }

    private void resultSet(ResultSet rows) throws SQLException {
        try (rows) {
            header(rows.getMetaData());
            while (rows.next()) {
                row(rows);
            }
            warnings(rows.getWarnings());
        }
    }

    private void detailedRows(ResultSet rows) throws SQLException {
        header(rows.getMetaData());
        while (rows.next()) {
            row(rows);
            objects(rows);
        }
        warnings(rows.getWarnings());
    }

    private void header(ResultSetMetaData columns) throws SQLException {
        StringBuilder header = new StringBuilder("columns");
        for (int column = 1; column <= columns.getColumnCount(); column++) {
            header.append(' ')
                    .append(escaped(columns.getColumnLabel(column)))
                    .append(':')
                    .append(columns.getColumnTypeName(column));
        }
        line(header.toString());
    }

    private void describe(ResultSetMetaData columns) throws SQLException {
        for (int column = 1; column <= columns.getColumnCount(); column++) {
            line("column " + escaped(columns.getColumnName(column))
                    + " type " + columns.getColumnType(column)
                    + " " + columns.getColumnTypeName(column)
                    + " class " + columns.getColumnClassName(column)
                    + " display " + columns.getColumnDisplaySize(column)
                    + " precision " + columns.getPrecision(column)
                    + " scale " + columns.getScale(column)
                    + " nullable " + columns.isNullable(column)
                    + " signed " + columns.isSigned(column)
                    + " case sensitive " + columns.isCaseSensitive(column)
                    + " searchable " + columns.isSearchable(column)
                    + " currency " + columns.isCurrency(column)
                    + " auto increment " + columns.isAutoIncrement(column)
                    + " read only " + columns.isReadOnly(column)
                    + " writable " + columns.isWritable(column)
                    + " table \"" + columns.getTableName(column)
                    + "\" schema \"" + columns.getSchemaName(column)
                    + "\" catalog \"" + columns.getCatalogName(column) + "\"");
        }
    }

    private void row(ResultSet rows) throws SQLException {
        StringBuilder row = new StringBuilder("row");
        for (int column = 1; column <= rows.getMetaData().getColumnCount(); column++) {
            row.append(" | ").append(escaped(rows.getString(column)));
        }
        line(row.toString());
    }

    private void objects(ResultSet rows) throws SQLException {
        StringBuilder objects = new StringBuilder("objects");
        for (int column = 1; column <= rows.getMetaData().getColumnCount(); column++) {
            Object value = rows.getObject(column);
            objects.append(" | ").append(value == null
                    ? "<null>"
                    : value.getClass().getName() + " " + escaped(value.toString()));
        }
        line(objects.toString());
    }

    private void transactionState(Connection connection) throws SQLException {
        BaseConnection known = connection.unwrap(BaseConnection.class);
        line("transaction " + known.getTransactionState().name().toLowerCase(Locale.ROOT));
    }

    void serverError(SQLException failure) throws SQLException {
        if (failure instanceof PSQLException refusal && refusal.getServerErrorMessage() != null) {
            serverMessage("error", refusal.getServerErrorMessage());
        } else {
            throw failure;
        }
    }

    private void error(SQLException failure) {
        if (failure instanceof PSQLException refusal && refusal.getServerErrorMessage() != null) {
            serverMessage("error", refusal.getServerErrorMessage());
        } else {
            line("error " + failure.getSQLState() + " " + errorText(failure.getMessage()));
        }
    }

    private void connectionWarnings(Connection connection) throws SQLException {
        warnings(connection.getWarnings());
        connection.clearWarnings();
    }

    private void warnings(SQLWarning first) {
        for (SQLWarning warning = first; warning != null; warning = warning.getNextWarning()) {
            if (warning instanceof PSQLWarning notice) {
                serverMessage("notice", notice.getServerErrorMessage());
            } else {
                line("notice " + warning.getSQLState() + " " + errorText(warning.getMessage()));
            }
        }
    }

    private void serverMessage(String kind, ServerErrorMessage message) {
        line(kind + " " + message.getSQLState() + " " + errorText(message.getMessage()));
        field("severity", message.getSeverity());
        field("detail", message.getDetail());
        field("hint", message.getHint());
        if (message.getPosition() != 0) {
            line("  position " + message.getPosition());
        }
        field("context", message.getWhere());
        field("schema", message.getSchema());
        field("table", message.getTable());
        field("column", message.getColumn());
        field("datatype", message.getDatatype());
        field("constraint", message.getConstraint());
        if (message.getInternalPosition() != 0) {
            line("  internal position " + message.getInternalPosition());
        }
        field("internal query", message.getInternalQuery());
    }

    private void field(String name, String value) {
        if (value != null) {
            line("  " + name + " " + errorText(value));
        }
    }

    private String errorText(String text) {
        return escaped(text == null ? null : text.replace(port, "PORT"));
    }

    static String escaped(String text) {
        if (text == null) {
            return "<null>";
        }
        return text.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r");
    }

    private void section(String name) {
        line("== " + name);
    }

    void line(String text) {
        out.print(text + "\n");
    }
}

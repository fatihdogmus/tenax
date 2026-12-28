#include <endian.h>
#include <libpq-fe.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define SPECIAL_TEXT "çğü € 𝄞 'single' \"double\" back\\slash line\nbreak"
#define PARAMETERS_QUERY "SELECT $1::int2, $2::int4, $3::int8, $4::text, $5::varchar, $6::bool"
#define COUNT_OF(array) (sizeof(array) / sizeof((array)[0]))

struct login {
	const char *user;
	const char *password;
	const char *dbname;
	const char *application_name;
	const char *options;
	const char *max_protocol_version;
};

static const char *server_host;
static const char *server_port;

static const char *const LOGIN_KEYWORDS[] = {
	"host", "port", "user", "password", "dbname", "application_name", "options", "max_protocol_version", NULL,
};

#define LOGIN_VALUES(login) \
	{ \
		server_host, server_port, (login).user, (login).password, \
		(login).dbname != NULL ? (login).dbname : "postgres", \
		(login).application_name, (login).options, (login).max_protocol_version, NULL, \
	}

static _Noreturn void surprise(const char *what, const char *detail)
{
	printf("surprise %s: %s\n", what, detail);
	exit(EXIT_FAILURE);
}

static void section(const char *name)
{
	printf("== %s\n", name);
}

static void print_without_port(const char *text)
{
	char needle[32];
	const char *found;
	size_t length;

	snprintf(needle, sizeof needle, "port %s ", server_port);
	while ((found = strstr(text, needle)) != NULL) {
		printf("%.*sport PORT ", (int) (found - text), text);
		text = found + strlen(needle);
	}
	length = strlen(text);
	if (length > 0 && text[length - 1] == '\n')
		length--;
	printf("%.*s\n", (int) length, text);
}

static void print_text(const char *text)
{
	for (; *text != '\0'; text++) {
		if (*text == '\n')
			fputs("\\n", stdout);
		else
			putchar(*text);
	}
}

static void print_value(const PGresult *result, int row, int column)
{
	if (PQgetisnull(result, row, column)) {
		fputs("<null>", stdout);
	} else if (PQfformat(result, column) == 1) {
		const unsigned char *bytes = (const unsigned char *) PQgetvalue(result, row, column);

		fputs("\\x", stdout);
		for (int at = 0; at < PQgetlength(result, row, column); at++)
			printf("%02x", bytes[at]);
	} else {
		print_text(PQgetvalue(result, row, column));
	}
}

static void print_columns(const PGresult *result)
{
	fputs("columns", stdout);
	for (int column = 0; column < PQnfields(result); column++)
		printf(" %s:%u", PQfname(result, column), PQftype(result, column));
	putchar('\n');
}

static void print_rows(const PGresult *result)
{
	print_columns(result);
	for (int row = 0; row < PQntuples(result); row++) {
		fputs("row", stdout);
		for (int column = 0; column < PQnfields(result); column++) {
			fputs(" | ", stdout);
			print_value(result, row, column);
		}
		putchar('\n');
	}
}

static void print_field(const PGresult *result, int code, const char *label)
{
	const char *value = PQresultErrorField(result, code);

	if (value != NULL)
		printf("  %s %s\n", label, value);
}

static void print_report(const char *kind, const PGresult *result)
{
	const char *sqlstate = PQresultErrorField(result, PG_DIAG_SQLSTATE);
	const char *message = PQresultErrorField(result, PG_DIAG_MESSAGE_PRIMARY);

	if (sqlstate == NULL || message == NULL)
		surprise(kind, PQresultErrorMessage(result));
	printf("%s %s %s\n", kind, sqlstate, message);
	print_field(result, PG_DIAG_MESSAGE_DETAIL, "detail");
	print_field(result, PG_DIAG_MESSAGE_HINT, "hint");
	print_field(result, PG_DIAG_STATEMENT_POSITION, "position");
	print_field(result, PG_DIAG_CONTEXT, "context");
	print_field(result, PG_DIAG_INTERNAL_POSITION, "internal position");
	print_field(result, PG_DIAG_INTERNAL_QUERY, "internal query");
	print_field(result, PG_DIAG_SCHEMA_NAME, "schema");
	print_field(result, PG_DIAG_TABLE_NAME, "table");
	print_field(result, PG_DIAG_COLUMN_NAME, "column");
	print_field(result, PG_DIAG_DATATYPE_NAME, "datatype");
	print_field(result, PG_DIAG_CONSTRAINT_NAME, "constraint");
	print_field(result, PG_DIAG_SEVERITY, "severity");
}

static void on_notice(void *argument, const PGresult *result)
{
	(void) argument;
	print_report("notice", result);
}

static void show_result(PGresult *result)
{
	switch (PQresultStatus(result)) {
	case PGRES_TUPLES_OK:
		print_rows(result);
		printf("tag %s\n", PQcmdStatus(result));
		break;
	case PGRES_TUPLES_CHUNK:
		print_rows(result);
		break;
	case PGRES_COMMAND_OK:
		printf("tag %s\n", PQcmdStatus(result));
		break;
	case PGRES_EMPTY_QUERY:
		puts("empty query");
		break;
	case PGRES_FATAL_ERROR:
		print_report("error", result);
		break;
	case PGRES_PIPELINE_SYNC:
		puts("pipeline sync");
		break;
	case PGRES_PIPELINE_ABORTED:
		puts("pipeline aborted, did not run");
		break;
	default:
		surprise("result status", PQresStatus(PQresultStatus(result)));
	}
}

static void show(PGconn *conn, PGresult *result)
{
	if (result == NULL)
		surprise("no result", PQerrorMessage(conn));
	show_result(result);
	PQclear(result);
}

static void drain(PGconn *conn)
{
	PGresult *result;

	while ((result = PQgetResult(conn)) != NULL) {
		show_result(result);
		PQclear(result);
	}
}

static void run(PGconn *conn, const char *query)
{
	if (!PQsendQuery(conn, query))
		surprise("send query", PQerrorMessage(conn));
	drain(conn);
}

static void show_transaction(PGconn *conn)
{
	switch (PQtransactionStatus(conn)) {
	case PQTRANS_IDLE:
		puts("transaction idle");
		break;
	case PQTRANS_INTRANS:
		puts("transaction open");
		break;
	case PQTRANS_INERROR:
		puts("transaction failed");
		break;
	default:
		surprise("transaction status", PQerrorMessage(conn));
	}
}

static void run_and_show_transaction(PGconn *conn, const char *query)
{
	run(conn, query);
	show_transaction(conn);
}

static void show_parameter(PGconn *conn, const char *name)
{
	const char *value = PQparameterStatus(conn, name);

	printf("parameter %s %s\n", name, value != NULL ? value : "<null>");
}

static PGconn *connect_to(struct login login)
{
	const char *values[] = LOGIN_VALUES(login);
	PGconn *conn = PQconnectdbParams(LOGIN_KEYWORDS, values, 0);

	if (PQstatus(conn) != CONNECTION_OK)
		surprise("connect", PQerrorMessage(conn));
	PQsetNoticeReceiver(conn, on_notice, NULL);
	return conn;
}

static void refusal_sqlstate(struct login login, char sqlstate[6])
{
	static const char prefix[] = "FATAL:  ";
	const char *values[] = LOGIN_VALUES(login);
	PGconn *conn = PQconnectStartParams(LOGIN_KEYWORDS, values, 0);
	PostgresPollingStatusType state = PGRES_POLLING_WRITING;
	const char *found;

	if (conn == NULL || PQstatus(conn) == CONNECTION_BAD)
		surprise("start to connect", conn != NULL ? PQerrorMessage(conn) : "out of memory");
	PQsetErrorVerbosity(conn, PQERRORS_SQLSTATE);
	while (state == PGRES_POLLING_READING || state == PGRES_POLLING_WRITING) {
		if (PQsocketPoll(PQsocket(conn), state == PGRES_POLLING_READING, state == PGRES_POLLING_WRITING, -1) < 0)
			surprise("poll", PQerrorMessage(conn));
		state = PQconnectPoll(conn);
	}
	found = strstr(PQerrorMessage(conn), prefix);
	snprintf(sqlstate, 6, "%.5s", found != NULL ? found + strlen(prefix) : "-");
	PQfinish(conn);
}

static void refused(struct login login)
{
	const char *values[] = LOGIN_VALUES(login);
	PGconn *conn = PQconnectdbParams(LOGIN_KEYWORDS, values, 0);
	char sqlstate[6];

	if (PQstatus(conn) != CONNECTION_BAD)
		surprise("login", "it was not refused");
	refusal_sqlstate(login, sqlstate);
	printf("error %s ", sqlstate);
	print_without_port(PQerrorMessage(conn));
	printf("needs password %d\n", PQconnectionNeedsPassword(conn));
	printf("used password %d\n", PQconnectionUsedPassword(conn));
	PQfinish(conn);
}

static double seconds_now(void)
{
	struct timespec now;

	clock_gettime(CLOCK_MONOTONIC, &now);
	return (double) now.tv_sec + (double) now.tv_nsec / 1e9;
}

static void ended_early(double started)
{
	printf("ended early %s\n", seconds_now() - started < 10 ? "yes" : "no");
}

static void wait_half_a_second(void)
{
	const struct timespec delay = {.tv_nsec = 500000000};

	nanosleep(&delay, NULL);
}

static FILE *trace_stream;
static char *trace_text;
static size_t trace_length;

static void start_trace(PGconn *conn)
{
	trace_stream = open_memstream(&trace_text, &trace_length);
	if (trace_stream == NULL)
		surprise("trace", "no memory stream");
	PQtrace(conn, trace_stream);
	PQsetTraceFlags(conn, PQTRACE_SUPPRESS_TIMESTAMPS | PQTRACE_REGRESS_MODE);
}

static void remove_all(char *line, const char *part)
{
	char *found;

	while ((found = strstr(line, part)) != NULL)
		memmove(found, found + strlen(part), strlen(found + strlen(part)) + 1);
}

static void print_trace_line(char *line)
{
	if (strstr(line, "\tErrorResponse\t") != NULL || strstr(line, "\tNoticeResponse\t") != NULL) {
		remove_all(line, " F \"SSSS\"");
		remove_all(line, " L \"SSSS\"");
		remove_all(line, " R \"SSSS\"");
	}
	printf("trace %s\n", line);
}

static void end_trace(PGconn *conn)
{
	char *line;
	char *end;

	PQuntrace(conn);
	if (fclose(trace_stream) != 0)
		surprise("trace", "the memory stream failed");
	for (line = trace_text; (end = strchr(line, '\n')) != NULL; line = end + 1) {
		*end = '\0';
		print_trace_line(line);
	}
	free(trace_text);
}

static void connect_with_trust(PGconn *conn)
{
	static const char *const reported[] = {
		"server_version", "server_encoding", "client_encoding", "DateStyle", "integer_datetimes",
		"standard_conforming_strings", "is_superuser", "session_authorization", "in_hot_standby", "TimeZone",
		"IntervalStyle", "search_path", "application_name", "default_transaction_read_only", "scram_iterations",
	};

	printf("server version %d\n", PQserverVersion(conn));
	printf("protocol version %d\n", PQprotocolVersion(conn));
	printf("full protocol version %d\n", PQfullProtocolVersion(conn));
	for (size_t at = 0; at < COUNT_OF(reported); at++)
		show_parameter(conn, reported[at]);
}

static void connect_with_a_password(const char *protocol)
{
	PGconn *conn = connect_to((struct login) {
		.user = "scram_user", .password = "correct horse", .max_protocol_version = protocol,
	});

	printf("full protocol version %d\n", PQfullProtocolVersion(conn));
	printf("used password %d\n", PQconnectionUsedPassword(conn));
	run(conn, "SELECT current_user, session_user");
	show_parameter(conn, "is_superuser");
	PQfinish(conn);
}

static void simple_query(PGconn *conn)
{
	run(conn, "SELECT 1 AS one, 'text' AS two, true AS three, 9223372036854775807 AS four");
	run(conn, "");
}

static void several_statements(PGconn *conn)
{
	run(conn, "SELECT 1 AS a; SELECT 2 AS b; SHOW server_version");
	run_and_show_transaction(conn, "SELECT 1; SELECT 1/0; SELECT 3");
}

static void text_parameters(PGconn *conn, const char *const *values)
{
	show(conn, PQexecParams(conn, PARAMETERS_QUERY, 6, NULL, values, NULL, NULL, 0));
}

static void binary_parameters(PGconn *conn, int16_t two, int32_t four, int64_t eight, char flag)
{
	const uint16_t wire_two = htobe16((uint16_t) two);
	const uint32_t wire_four = htobe32((uint32_t) four);
	const uint64_t wire_eight = htobe64((uint64_t) eight);
	const Oid types[] = {21, 23, 20, 25, 1043, 16};
	const char *values[] = {
		(const char *) &wire_two, (const char *) &wire_four, (const char *) &wire_eight,
		SPECIAL_TEXT, SPECIAL_TEXT, &flag,
	};
	const int lengths[] = {
		sizeof wire_two, sizeof wire_four, sizeof wire_eight,
		(int) strlen(SPECIAL_TEXT), (int) strlen(SPECIAL_TEXT), sizeof flag,
	};
	const int formats[] = {1, 1, 1, 1, 1, 1};

	show(conn, PQexecParams(conn, PARAMETERS_QUERY, 6, types, values, lengths, formats, 1));
}

static void parameters(PGconn *conn)
{
	const char *const smallest[] = {
		"-32768", "-2147483648", "-9223372036854775808", SPECIAL_TEXT, SPECIAL_TEXT, "f",
	};
	const char *const largest[] = {
		"32767", "2147483647", "9223372036854775807", SPECIAL_TEXT, SPECIAL_TEXT, "t",
	};

	start_trace(conn);
	text_parameters(conn, smallest);
	text_parameters(conn, largest);
	binary_parameters(conn, INT16_MIN, INT32_MIN, INT64_MIN, 0);
	binary_parameters(conn, INT16_MAX, INT32_MAX, INT64_MAX, 1);
	end_trace(conn);
}

static void null_and_empty(PGconn *conn)
{
	const char *const values[] = {NULL, ""};

	show(conn, PQexecParams(conn, "SELECT $1::text, $2::text", 2, NULL, values, NULL, NULL, 0));
	show(conn, PQexecParams(conn, "SELECT $1::text, $2::text", 2, NULL, values, NULL, NULL, 1));
	run(conn, "SELECT NULL, '', NULL::int4");
}

static void describe_prepared(PGconn *conn, const char *name)
{
	PGresult *result = PQdescribePrepared(conn, name);

	if (PQresultStatus(result) != PGRES_COMMAND_OK)
		surprise("describe", PQresultErrorMessage(result));
	fputs("parameter types", stdout);
	for (int at = 0; at < PQnparams(result); at++)
		printf(" %u", PQparamtype(result, at));
	putchar('\n');
	print_columns(result);
	PQclear(result);
}

static void prepared_statement(PGconn *conn)
{
	show(conn, PQprepare(conn, "adds", "SELECT $1::int4 + 1, $2::text", 0, NULL));
	describe_prepared(conn, "adds");
	for (int attempt = 1; attempt <= 8; attempt++) {
		char number[16];
		char text[16];
		const char *const values[] = {number, text};

		snprintf(number, sizeof number, "%d", attempt);
		snprintf(text, sizeof text, "run %d", attempt);
		show(conn, PQexecPrepared(conn, "adds", 2, values, NULL, NULL, 0));
	}
	show(conn, PQclosePrepared(conn, "adds"));
	{
		const char *const values[] = {"9", "run 9"};

		show(conn, PQexecPrepared(conn, "adds", 2, values, NULL, NULL, 0));
	}
}

static void rows_in_portions(PGconn *conn, const char *query)
{
	PGresult *result;

	if (!PQsendQuery(conn, query) || !PQsetChunkedRowsMode(conn, 2))
		surprise("send in portions", PQerrorMessage(conn));
	while ((result = PQgetResult(conn)) != NULL) {
		if (PQresultStatus(result) == PGRES_TUPLES_CHUNK || PQresultStatus(result) == PGRES_TUPLES_OK)
			printf("portion %d\n", PQntuples(result));
		show_result(result);
		PQclear(result);
	}
}

static void row_limit(PGconn *conn)
{
	rows_in_portions(conn, "VALUES (1), (2), (3), (4), (5)");
	rows_in_portions(conn, "VALUES (1), (2), (3), (1 / current_setting('lock_timeout')::int4), (5)");
}

static void queue(PGconn *conn, const char *query, const char *value)
{
	const char *const values[] = {value};

	if (!PQsendQueryParams(conn, query, 1, NULL, values, NULL, NULL, 0))
		surprise("send in a pipeline", PQerrorMessage(conn));
}

static void show_pipeline_status(PGconn *conn)
{
	switch (PQpipelineStatus(conn)) {
	case PQ_PIPELINE_ON:
		puts("pipeline on");
		break;
	case PQ_PIPELINE_ABORTED:
		puts("pipeline failed");
		break;
	default:
		puts("pipeline off");
		break;
	}
}

static void read_pipeline(PGconn *conn, int statements)
{
	if (!PQpipelineSync(conn))
		surprise("sync", PQerrorMessage(conn));
	for (int statement = 0; statement < statements; statement++) {
		drain(conn);
		show_pipeline_status(conn);
	}
	show(conn, PQgetResult(conn));
	show_pipeline_status(conn);
}

static void pipeline(PGconn *conn)
{
	start_trace(conn);
	if (!PQenterPipelineMode(conn))
		surprise("enter the pipeline", PQerrorMessage(conn));
	queue(conn, "SELECT $1::int4 AS first", "1");
	queue(conn, "SELECT $1::text AS second", "two");
	queue(conn, "SELECT $1::int4 * 2 AS third", "3");
	read_pipeline(conn, 3);
	queue(conn, "SELECT $1::int4 AS first", "1");
	queue(conn, "SELECT 1 / $1::int4 AS second", "0");
	queue(conn, "SELECT $1::int4 AS third", "3");
	read_pipeline(conn, 3);
	if (!PQexitPipelineMode(conn))
		surprise("leave the pipeline", PQerrorMessage(conn));
	show_pipeline_status(conn);
	run(conn, "SELECT 1 AS after_pipeline");
	end_trace(conn);
}

static void errors(PGconn *conn)
{
	static const char *const queries[] = {
		"SELECT missing", "SELEC 1", "SELECT 1/0", "SELECT 'x'::int4", "SELECT 1 + true",
		"SELECT 32767::int2 + 1::int2",
	};
	const char *const not_a_number[] = {"abc"};

	for (size_t at = 0; at < COUNT_OF(queries); at++) {
		run_and_show_transaction(conn, queries[at]);
		run(conn, "SELECT 1 AS works");
	}
	show(conn, PQexecParams(conn, "SELECT $1::int4", 1, NULL, not_a_number, NULL, NULL, 0));
	run(conn, "SELECT 1 AS works");
	show(conn, PQexecParams(conn, "SELECT $1::int4", 0, NULL, NULL, NULL, NULL, 0));
	run(conn, "SELECT 1 AS works");
}

static void error_in_a_transaction(PGconn *conn)
{
	run_and_show_transaction(conn, "BEGIN");
	run_and_show_transaction(conn, "SELECT 1 AS good");
	run_and_show_transaction(conn, "SELECT 1/0");
	run_and_show_transaction(conn, "SELECT 2 AS refused");
	run_and_show_transaction(conn, "ROLLBACK");
	run_and_show_transaction(conn, "SELECT 3 AS again");
}

static void commit(PGconn *conn)
{
	run_and_show_transaction(conn, "BEGIN");
	run_and_show_transaction(conn, "SELECT 1 AS a");
	run_and_show_transaction(conn, "COMMIT");
	run_and_show_transaction(conn, "COMMIT");
	run_and_show_transaction(conn, "ROLLBACK");
	run_and_show_transaction(conn, "BEGIN");
	run_and_show_transaction(conn, "SELECT 1/0");
	run_and_show_transaction(conn, "COMMIT");
	run_and_show_transaction(conn, "SELECT 2 AS a");
}

struct decimal {
	const char *text;
	int16_t weight;
	uint16_t sign;
	uint16_t scale;
	uint16_t count;
	uint16_t digits[6];
};

struct arguments {
	int binary;
	int count;
	Oid types[5];
	const char *values[5];
	int lengths[5];
	int formats[5];
	unsigned char bytes[5][32];
};

static int add_argument(struct arguments *arguments, Oid type)
{
	const int at = arguments->count++;

	arguments->types[at] = type;
	arguments->formats[at] = arguments->binary;
	arguments->values[at] = (const char *) arguments->bytes[at];
	return at;
}

static void add_null(struct arguments *arguments, Oid type)
{
	const int at = add_argument(arguments, type);

	arguments->values[at] = NULL;
	arguments->lengths[at] = 0;
}

static void add_integer(struct arguments *arguments, Oid type, int64_t value)
{
	const int at = add_argument(arguments, type);

	if (!arguments->binary) {
		arguments->lengths[at] = snprintf((char *) arguments->bytes[at], sizeof arguments->bytes[at],
			"%lld", (long long) value);
	} else if (type == 23) {
		const uint32_t wire = htobe32((uint32_t) value);

		memcpy(arguments->bytes[at], &wire, sizeof wire);
		arguments->lengths[at] = sizeof wire;
	} else {
		const uint64_t wire = htobe64((uint64_t) value);

		memcpy(arguments->bytes[at], &wire, sizeof wire);
		arguments->lengths[at] = sizeof wire;
	}
}

static void add_text(struct arguments *arguments, const char *value)
{
	const int at = add_argument(arguments, 25);

	arguments->values[at] = value;
	arguments->lengths[at] = (int) strlen(value);
}

static void add_bool(struct arguments *arguments, int value)
{
	const int at = add_argument(arguments, 16);

	if (arguments->binary) {
		arguments->bytes[at][0] = (unsigned char) value;
		arguments->lengths[at] = 1;
	} else {
		arguments->values[at] = value ? "t" : "f";
		arguments->lengths[at] = 1;
	}
}

static void add_numeric(struct arguments *arguments, const struct decimal *value)
{
	const int at = add_argument(arguments, 1700);
	const uint16_t header[] = {value->count, (uint16_t) value->weight, value->sign, value->scale};
	int length = 0;

	if (!arguments->binary) {
		arguments->values[at] = value->text;
		arguments->lengths[at] = (int) strlen(value->text);
		return;
	}
	for (size_t part = 0; part < COUNT_OF(header); part++, length += 2) {
		const uint16_t wire = htobe16(header[part]);

		memcpy(arguments->bytes[at] + length, &wire, sizeof wire);
	}
	for (int digit = 0; digit < value->count; digit++, length += 2) {
		const uint16_t wire = htobe16(value->digits[digit]);

		memcpy(arguments->bytes[at] + length, &wire, sizeof wire);
	}
	arguments->lengths[at] = length;
}

static void execute_with(PGconn *conn, const char *query, const struct arguments *arguments)
{
	show(conn, PQexecParams(conn, query, arguments->count, arguments->binary ? arguments->types : NULL,
		arguments->values, arguments->lengths, arguments->formats, arguments->binary));
}

static void insert_row(PGconn *conn, const char *query, int binary, int32_t id, const int64_t *big,
	const char *label, const int *flag, const struct decimal *amount)
{
	struct arguments arguments = {.binary = binary};

	add_integer(&arguments, 23, id);
	if (big != NULL)
		add_integer(&arguments, 20, *big);
	else
		add_null(&arguments, 20);
	if (label != NULL)
		add_text(&arguments, label);
	else
		add_null(&arguments, 25);
	if (flag != NULL)
		add_bool(&arguments, *flag);
	else
		add_null(&arguments, 16);
	if (amount != NULL)
		add_numeric(&arguments, amount);
	else
		add_null(&arguments, 1700);
	execute_with(conn, query, &arguments);
}

static void ignore_notice(void *argument, const PGresult *result)
{
	(void) argument;
	(void) result;
}

static void forget(const char *table)
{
	PGconn *conn = connect_to((struct login) {.user = "postgres"});
	PGresult *result;
	char query[128];

	PQsetNoticeReceiver(conn, ignore_notice, NULL);
	snprintf(query, sizeof query, "DROP TABLE IF EXISTS %s", table);
	result = PQexec(conn, query);
	if (PQresultStatus(result) != PGRES_COMMAND_OK)
		surprise("drop", PQresultErrorMessage(result));
	PQclear(result);
	PQfinish(conn);
}

static void table_in_form(PGconn *conn, int binary)
{
	static const struct decimal huge = {
		.text = "99999999999999999999.5", .weight = 4, .scale = 1, .count = 6,
		.digits = {9999, 9999, 9999, 9999, 9999, 5000},
	};
	static const struct decimal mixed = {
		.text = "12345.6789", .weight = 1, .scale = 4, .count = 3, .digits = {1, 2345, 6789},
	};
	static const struct decimal hundred = {.text = "100.00", .scale = 2, .count = 1, .digits = {100}};
	static const struct decimal tiny = {
		.text = "-0.000001", .weight = -2, .sign = 0x4000, .scale = 6, .count = 1, .digits = {100},
	};
	static const struct decimal added = {.text = "1.5", .scale = 1, .count = 2, .digits = {1, 5000}};
	static const struct decimal returned = {.text = "7.25", .scale = 2, .count = 2, .digits = {7, 2500}};
	static const int64_t five_billion = 5000000000;
	static const int64_t largest = INT64_MAX;
	static const int64_t smallest = INT64_MIN;
	static const int64_t zero = 0;
	static const int64_t minus_one = -1;
	static const int yes = 1;
	static const int no = 0;
	const char *const insert = "INSERT INTO libpq_table VALUES ($1, $2, $3, $4, $5)";
	const char *const read = "SELECT id, big, label, flag, amount FROM libpq_table ORDER BY id";
	struct arguments nothing = {.binary = binary};
	struct arguments change = {.binary = binary};
	struct arguments nobody = {.binary = binary};
	struct arguments removal = {.binary = binary};

	printf("form %s\n", binary ? "binary" : "text");
	run(conn, "CREATE TABLE libpq_table (id int4 PRIMARY KEY, big int8, label text, flag bool, amount numeric)");
	insert_row(conn, insert, binary, 5, &five_billion, "fifth", &no, &huge);
	insert_row(conn, insert, binary, 2, NULL, NULL, NULL, NULL);
	insert_row(conn, insert, binary, 1, &largest, "first", &yes, &mixed);
	insert_row(conn, insert, binary, 4, &zero, "", &yes, &hundred);
	insert_row(conn, insert, binary, 3, &smallest, SPECIAL_TEXT, &no, &tiny);
	execute_with(conn, read, &nothing);
	add_numeric(&change, &added);
	add_text(&change, "changed");
	add_integer(&change, 23, 3);
	execute_with(conn, "UPDATE libpq_table SET amount = amount + $1, label = $2 WHERE id >= $3", &change);
	add_text(&nobody, "nobody");
	add_integer(&nobody, 23, 99);
	execute_with(conn, "UPDATE libpq_table SET label = $1 WHERE id = $2", &nobody);
	add_bool(&removal, 0);
	execute_with(conn, "DELETE FROM libpq_table WHERE flag = $1", &removal);
	insert_row(conn, "INSERT INTO libpq_table VALUES ($1, $2, $3, $4, $5) RETURNING id, big, label, flag, amount",
		binary, 6, &minus_one, "sixth", &yes, &returned);
	execute_with(conn, read, &nothing);
	run(conn, "DROP TABLE libpq_table");
	execute_with(conn, "SELECT id FROM libpq_table", &nothing);
}

static void table(PGconn *conn)
{
	forget("libpq_table");
	table_in_form(conn, 0);
	table_in_form(conn, 1);
}

static void savepoints(PGconn *conn)
{
	static const char *const statements[] = {
		"CREATE TABLE libpq_saved (id int4 PRIMARY KEY, label text)",
		"BEGIN",
		"INSERT INTO libpq_saved VALUES (1, 'kept')",
		"SAVEPOINT before_error",
		"UPDATE libpq_saved SET label = 'changed' WHERE id = 1",
		"INSERT INTO libpq_saved VALUES (2, 'undone')",
		"INSERT INTO libpq_saved VALUES (1, 'duplicate')",
		"SELECT 1 AS refused",
		"ROLLBACK TO SAVEPOINT before_error",
		"SELECT id, label FROM libpq_saved ORDER BY id",
		"SAVEPOINT released",
		"INSERT INTO libpq_saved VALUES (3, 'released')",
		"RELEASE SAVEPOINT released",
		"SAVEPOINT outer_point",
		"SAVEPOINT inner_point",
		"INSERT INTO libpq_saved VALUES (4, 'released and then undone')",
		"RELEASE SAVEPOINT inner_point",
		"SELECT id, label FROM libpq_saved ORDER BY id",
		"ROLLBACK TO SAVEPOINT inner_point",
		"ROLLBACK TO SAVEPOINT outer_point",
		"INSERT INTO libpq_saved VALUES (5, 'after')",
		"COMMIT",
		"SELECT id, label FROM libpq_saved ORDER BY id",
		"DROP TABLE libpq_saved",
	};

	forget("libpq_saved");
	for (size_t at = 0; at < COUNT_OF(statements); at++)
		run_and_show_transaction(conn, statements[at]);
}

static void attempt(PGconn *conn, const char *step, const char *query)
{
	PGresult *result = PQexec(conn, query);
	const char *sqlstate;

	if (result == NULL)
		surprise("no result", PQerrorMessage(conn));
	if (PQresultStatus(result) == PGRES_COMMAND_OK || PQresultStatus(result) == PGRES_TUPLES_OK) {
		printf("%s ok\n", step);
	} else {
		sqlstate = PQresultErrorField(result, PG_DIAG_SQLSTATE);
		if (sqlstate == NULL)
			surprise(step, PQresultErrorMessage(result));
		printf("%s %s\n", step, sqlstate);
	}
	PQclear(result);
}

static void wait_for_a_renewal(void)
{
	const struct timespec delay = {.tv_sec = 7};

	nanosleep(&delay, NULL);
}

static void lost_snapshot(void)
{
	const char *const read = "SELECT v FROM libpq_lost ORDER BY id";
	PGconn *first;
	PGconn *second;
	PGconn *third;

	forget("libpq_lost");
	third = connect_to((struct login) {.user = "postgres"});
	run(third, "CREATE TABLE libpq_lost (id int4 PRIMARY KEY, v int4)");
	run(third, "INSERT INTO libpq_lost VALUES (1, 10), (2, 20)");
	first = connect_to((struct login) {.user = "postgres"});
	second = connect_to((struct login) {.user = "postgres"});
	attempt(first, "begin", "BEGIN ISOLATION LEVEL SERIALIZABLE");
	attempt(first, "savepoint", "SAVEPOINT before_reading");
	attempt(first, "first read", read);
	attempt(second, "second begin", "BEGIN ISOLATION LEVEL SERIALIZABLE");
	attempt(second, "second read", read);
	attempt(first, "first change", "UPDATE libpq_lost SET v = 11 WHERE id = 1");
	attempt(second, "second change", "UPDATE libpq_lost SET v = 21 WHERE id = 2");
	attempt(second, "second commit", "COMMIT");
	wait_for_a_renewal();
	attempt(first, "next select", read);
	attempt(first, "rollback to", "ROLLBACK TO SAVEPOINT before_reading");
	attempt(first, "same select again", read);
	attempt(first, "rollback to", "ROLLBACK TO SAVEPOINT before_reading");
	attempt(first, "select 1", "SELECT 1");
	attempt(first, "commit", "COMMIT");
	run(third, "SELECT id, v FROM libpq_lost ORDER BY id");
	run(third, "DROP TABLE libpq_lost");
	PQfinish(first);
	PQfinish(second);
	PQfinish(third);
}

static void show_in_transaction(PGconn *conn, const char *begin)
{
	run(conn, begin);
	run(conn, "SHOW transaction_isolation");
	run(conn, "SHOW transaction_read_only");
	run(conn, "SHOW transaction_deferrable");
	run(conn, "COMMIT");
}

static void isolation_level(PGconn *conn)
{
	static const char *const levels[] = {"READ UNCOMMITTED", "READ COMMITTED", "REPEATABLE READ", "SERIALIZABLE"};
	char query[128];

	run(conn, "SHOW transaction_isolation");
	for (size_t at = 0; at < COUNT_OF(levels); at++) {
		snprintf(query, sizeof query, "SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL %s", levels[at]);
		run(conn, query);
		show_in_transaction(conn, "BEGIN");
	}
	run(conn, "RESET default_transaction_isolation");
	for (size_t at = 0; at < COUNT_OF(levels); at++) {
		snprintf(query, sizeof query, "BEGIN ISOLATION LEVEL %s", levels[at]);
		show_in_transaction(conn, query);
	}
	show_in_transaction(conn, "BEGIN ISOLATION LEVEL SERIALIZABLE READ ONLY DEFERRABLE");
	run(conn, "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY, DEFERRABLE");
	show_parameter(conn, "default_transaction_read_only");
	show_in_transaction(conn, "BEGIN");
	run(conn, "RESET default_transaction_read_only");
	run(conn, "RESET default_transaction_deferrable");
	show_parameter(conn, "default_transaction_read_only");
}

static void application_name(void)
{
	PGconn *conn = connect_to((struct login) {.user = "postgres", .application_name = "drivers"});

	show_parameter(conn, "application_name");
	run(conn, "SHOW application_name");
	run(conn, "SET application_name = 'changed'");
	show_parameter(conn, "application_name");
	run(conn, "SHOW application_name");
	run(conn, "RESET application_name");
	show_parameter(conn, "application_name");
	PQfinish(conn);
}

static void change_time_zone(PGconn *conn)
{
	show_parameter(conn, "TimeZone");
	run(conn, "SHOW timezone");
	run(conn, "SET TIME ZONE 'America/New_York'");
	show_parameter(conn, "TimeZone");
	run(conn, "SHOW timezone");
	run(conn, "RESET timezone");
	show_parameter(conn, "TimeZone");
	run(conn, "SHOW timezone");
	PQfinish(conn);
}

static void time_zone(void)
{
	PGconn *conn;

	change_time_zone(connect_to((struct login) {.user = "postgres", .options = "-c TimeZone=Asia/Tokyo"}));
	if (setenv("PGTZ", "Europe/Istanbul", 1) != 0)
		surprise("environment", "PGTZ was not set");
	conn = connect_to((struct login) {.user = "postgres"});
	if (unsetenv("PGTZ") != 0)
		surprise("environment", "PGTZ was not removed");
	change_time_zone(conn);
}

static void send_cancel(PGconn *conn)
{
	PGcancelConn *cancel = PQcancelCreate(conn);

	if (!PQcancelBlocking(cancel))
		surprise("cancel", PQcancelErrorMessage(cancel));
	puts("cancel request sent");
	PQcancelFinish(cancel);
}

static void cancel(PGconn *conn)
{
	const double started = seconds_now();

	printf("full protocol version %d\n", PQfullProtocolVersion(conn));
	if (!PQsendQuery(conn, "SELECT pg_sleep(30)"))
		surprise("send query", PQerrorMessage(conn));
	wait_half_a_second();
	send_cancel(conn);
	drain(conn);
	ended_early(started);
	run(conn, "SELECT 1 AS after_cancel");
	send_cancel(conn);
	wait_half_a_second();
	run(conn, "SELECT 1 AS after_idle_cancel");
}

static void query_timeout(PGconn *conn)
{
	double started;

	run(conn, "SET statement_timeout = 500");
	started = seconds_now();
	run(conn, "SELECT pg_sleep(30)");
	ended_early(started);
	run(conn, "SET statement_timeout = 0");
	run(conn, "SELECT pg_sleep(0.6)");
}

static void reconnect(PGconn *conn)
{
	run(conn, "SET application_name = 'before reconnect'");
	show_parameter(conn, "application_name");
	PQreset(conn);
	if (PQstatus(conn) != CONNECTION_OK)
		surprise("reset", PQerrorMessage(conn));
	show_parameter(conn, "application_name");
	run(conn, "SHOW application_name");
	run_and_show_transaction(conn, "SELECT 1 AS after_reconnect");
}

int main(int argc, char **argv)
{
	PGconn *conn;
	PGconn *long_key;

	if (argc != 3)
		surprise("usage", "HOST PORT");
	server_host = argv[1];
	server_port = argv[2];

	section("connect with trust");
	conn = connect_to((struct login) {.user = "postgres"});
	connect_with_trust(conn);
	long_key = connect_to((struct login) {.user = "postgres", .max_protocol_version = "3.2"});
	connect_with_trust(long_key);
	PQfinish(long_key);

	section("connect with a password");
	connect_with_a_password(NULL);
	connect_with_a_password("3.2");

	section("wrong password");
	refused((struct login) {.user = "scram_user", .password = "wrong horse"});

	section("unknown user");
	refused((struct login) {.user = "nobody_here"});

	section("unknown user with a password");
	refused((struct login) {.user = "scram_nobody", .password = "correct horse"});

	section("unknown database");
	refused((struct login) {.user = "postgres", .dbname = "no_such_database"});

	section("simple query");
	simple_query(conn);

	section("several statements");
	several_statements(conn);

	section("parameters");
	parameters(conn);

	section("null and empty");
	null_and_empty(conn);

	section("prepared statement");
	prepared_statement(conn);

	section("row limit");
	row_limit(conn);

	section("pipeline");
	pipeline(conn);

	section("errors");
	errors(conn);

	section("error in a transaction");
	error_in_a_transaction(conn);

	section("commit");
	commit(conn);

	section("table");
	table(conn);

	section("savepoints");
	savepoints(conn);

	section("a lost snapshot");
	lost_snapshot();

	section("isolation level");
	isolation_level(conn);

	section("application name");
	application_name();

	section("time zone");
	time_zone();

	section("cancel");
	cancel(conn);
	long_key = connect_to((struct login) {.user = "postgres", .max_protocol_version = "3.2"});
	cancel(long_key);
	PQfinish(long_key);

	section("query timeout");
	query_timeout(conn);

	section("reconnect");
	reconnect(conn);
	PQfinish(conn);

	section("end");
	return EXIT_SUCCESS;
}

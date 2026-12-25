#include <netinet/in.h>
#include <netinet/tcp.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/socket.h>

#include "pg_query.h"
#include "pg_query_internal.h"
#include "pg_query_fingerprint.h"
#include "pg_query_outfuncs.h"
#include "parser/parser.h"

enum part { TREE_OR_MESSAGE, SQLSTATE, DETAIL, HINT, PARTS };

struct tenax_pg_result {
	char *parts[PARTS];
	uint64_t *fingerprints;
	size_t statements;
	int cursor;
	int failed;
	int out_of_memory;
};

static void keep_part(struct tenax_pg_result *result, enum part part, const char *text)
{
	if (text == NULL)
		return;
	free(result->parts[part]);
	result->parts[part] = strdup(text);
	if (result->parts[part] == NULL)
		result->out_of_memory = 1;
}

static void keep_fingerprints(struct tenax_pg_result *result, const List *tree)
{
	const ListCell *statement;
	MemoryContext scratch, context;

	if (tree == NIL)
		return;
	result->fingerprints = malloc(list_length(tree) * sizeof *result->fingerprints);
	if (result->fingerprints == NULL) {
		result->out_of_memory = 1;
		return;
	}
	scratch = AllocSetContextCreate(CurrentMemoryContext, "one fingerprint", ALLOCSET_DEFAULT_SIZES);
	context = MemoryContextSwitchTo(scratch);
	foreach(statement, tree) {
		result->fingerprints[result->statements++] = pg_query_fingerprint_node(lfirst(statement));
		MemoryContextReset(scratch);
	}
	MemoryContextSwitchTo(context);
}

static void keep_sqlstate(struct tenax_pg_result *result, int code)
{
	char text[6] = {0};

	for (int i = 0; i < 5; i++, code >>= 6)
		text[i] = PGUNSIXBIT(code);
	keep_part(result, SQLSTATE, text);
}

static void keep_error(struct tenax_pg_result *result)
{
	ErrorData *error = CopyErrorData();

	result->failed = 1;
	keep_part(result, TREE_OR_MESSAGE, error->message);
	keep_sqlstate(result, error->sqlerrcode);
	keep_part(result, DETAIL, error->detail);
	keep_part(result, HINT, error->hint);
	result->cursor = error->cursorpos;
}

void tenax_pg_free(void *handle)
{
	struct tenax_pg_result *result = handle;

	for (int part = 0; part < PARTS; part++)
		free(result->parts[part]);
	free(result->fingerprints);
	free(result);
}

void *tenax_pg_parse(const char *sql)
{
	struct tenax_pg_result *result = calloc(1, sizeof *result);
	MemoryContext context;

	if (result == NULL)
		return NULL;

	context = pg_query_enter_memory_context();
	PG_TRY();
	{
		List *tree = raw_parser(sql, RAW_PARSE_DEFAULT);

		keep_part(result, TREE_OR_MESSAGE, pg_query_nodes_to_json(tree));
		keep_fingerprints(result, tree);
	}
	PG_CATCH();
	{
		MemoryContextSwitchTo(context);
		keep_error(result);
		FlushErrorState();
	}
	PG_END_TRY();
	pg_query_exit_memory_context(context);
	if (result->out_of_memory) {
		tenax_pg_free(result);
		return NULL;
	}
	return result;
}

int32_t tenax_pg_failed(const void *handle)
{
	return ((const struct tenax_pg_result *) handle)->failed;
}

static const char *part_of(const void *handle, int32_t part)
{
	return ((const struct tenax_pg_result *) handle)->parts[part];
}

uint64_t tenax_pg_len(const void *handle, int32_t part)
{
	const char *text = part_of(handle, part);

	return text == NULL ? 0 : strlen(text);
}

void tenax_pg_copy(const void *handle, int32_t part, uint8_t *out, size_t len)
{
	if (len != 0)
		memcpy(out, part_of(handle, part), len);
}

uint64_t tenax_pg_statements(const void *handle)
{
	return ((const struct tenax_pg_result *) handle)->statements;
}

void tenax_pg_copy_fingerprints(const void *handle, uint64_t *out, size_t len)
{
	if (len != 0)
		memcpy(out, ((const struct tenax_pg_result *) handle)->fingerprints, len * sizeof *out);
}

uint64_t tenax_pg_cursor(const void *handle)
{
	int cursor = ((const struct tenax_pg_result *) handle)->cursor;

	return cursor > 0 ? cursor : 0;
}

static int set_option(int fd, int level, int option, uint32_t value)
{
	int wanted = value;

	return setsockopt(fd, level, option, &wanted, sizeof wanted) == 0;
}

static int set_tcp_option_unless_zero(int fd, int option, uint32_t value)
{
	return value == 0 || set_option(fd, IPPROTO_TCP, option, value);
}

int32_t tenax_os_keep_alive(int32_t fd, uint32_t idle_seconds, uint32_t interval_seconds, uint32_t count,
			    uint32_t user_timeout_ms)
{
	int kept = set_option(fd, SOL_SOCKET, SO_KEEPALIVE, 1);

	kept &= set_tcp_option_unless_zero(fd, TCP_KEEPIDLE, idle_seconds);
	kept &= set_tcp_option_unless_zero(fd, TCP_KEEPINTVL, interval_seconds);
	kept &= set_tcp_option_unless_zero(fd, TCP_KEEPCNT, count);
	kept &= set_tcp_option_unless_zero(fd, TCP_USER_TIMEOUT, user_timeout_ms);
	return kept;
}

int32_t tenax_os_socket_option(int32_t fd, int32_t which)
{
	static const struct {
		int level;
		int option;
	} known[] = {
		{SOL_SOCKET, SO_KEEPALIVE},	{IPPROTO_TCP, TCP_KEEPIDLE},	  {IPPROTO_TCP, TCP_KEEPINTVL},
		{IPPROTO_TCP, TCP_KEEPCNT},	{IPPROTO_TCP, TCP_USER_TIMEOUT},
	};
	int value = 0;
	socklen_t size = sizeof value;

	if (getsockopt(fd, known[which].level, known[which].option, &value, &size) != 0)
		return -1;
	return value;
}

uint64_t tenax_os_raise_open_files(uint64_t wanted)
{
	struct rlimit limit = {0};

	getrlimit(RLIMIT_NOFILE, &limit);
	if (wanted > limit.rlim_max)
		wanted = limit.rlim_max;
	if (wanted > limit.rlim_cur) {
		limit.rlim_cur = wanted;
		setrlimit(RLIMIT_NOFILE, &limit);
		getrlimit(RLIMIT_NOFILE, &limit);
	}
	return limit.rlim_cur;
}

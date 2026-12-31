#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "pg_query.h"
#include "pg_query_internal.h"
#include "pg_query_fingerprint.h"
#include "pg_query_outfuncs.h"
#include "parser/parser.h"

enum part { TREE_OR_MESSAGE, SQLSTATE, DETAIL, HINT, PARTS };

struct tenax_pg_report {
	char *parts[PARTS];
	int cursor;
};

struct tenax_pg_result {
	struct tenax_pg_report *reports;
	size_t count;
	size_t room;
	uint64_t *fingerprints;
	size_t statements;
	int failed;
	int out_of_memory;
};

static __thread struct tenax_pg_result *collecting;

static int add_report(struct tenax_pg_result *result)
{
	if (result->count == result->room) {
		size_t room = result->room * 2 + 1;
		struct tenax_pg_report *reports = realloc(result->reports, room * sizeof *reports);

		if (reports == NULL) {
			result->out_of_memory = 1;
			return 0;
		}
		result->reports = reports;
		result->room = room;
	}
	memset(&result->reports[result->count++], 0, sizeof *result->reports);
	return 1;
}

static void keep_part(struct tenax_pg_result *result, size_t report, enum part part, const char *text)
{
	char **kept = &result->reports[report].parts[part];

	if (text == NULL)
		return;
	free(*kept);
	*kept = strdup(text);
	if (*kept == NULL)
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

static void keep_report(struct tenax_pg_result *result, size_t report, const ErrorData *data)
{
	char sqlstate[6] = {0};
	int code = data->sqlerrcode;

	for (int i = 0; i < 5; i++, code >>= 6)
		sqlstate[i] = PGUNSIXBIT(code);
	keep_part(result, report, TREE_OR_MESSAGE, data->message);
	keep_part(result, report, SQLSTATE, sqlstate);
	keep_part(result, report, DETAIL, data->detail);
	keep_part(result, report, HINT, data->hint);
	result->reports[report].cursor = data->cursorpos;
}

static void keep_warning(ErrorData *data)
{
	data->output_to_server = false;
	if (collecting == NULL)
		return;
	if (data->elevel == WARNING && add_report(collecting))
		keep_report(collecting, collecting->count - 1, data);
}

void tenax_pg_free(void *handle)
{
	struct tenax_pg_result *result = handle;

	for (size_t report = 0; report < result->count; report++)
		for (int part = 0; part < PARTS; part++)
			free(result->reports[report].parts[part]);
	free(result->reports);
	free(result->fingerprints);
	free(result);
}

void *tenax_pg_parse(const char *sql, int32_t reads_conforming, int32_t warns_of_escapes, int32_t quote_rule)
{
	struct tenax_pg_result *result = calloc(1, sizeof *result);
	MemoryContext context;

	if (result == NULL)
		return NULL;
	if (!add_report(result)) {
		tenax_pg_free(result);
		return NULL;
	}

	standard_conforming_strings = reads_conforming != 0;
	escape_string_warning = warns_of_escapes != 0;
	backslash_quote = quote_rule;
	context = pg_query_enter_memory_context();
	collecting = result;
	emit_log_hook = keep_warning;
	PG_TRY();
	{
		List *tree = raw_parser(sql, RAW_PARSE_DEFAULT);

		collecting = NULL;
		keep_part(result, 0, TREE_OR_MESSAGE, pg_query_nodes_to_json(tree));
		keep_fingerprints(result, tree);
	}
	PG_CATCH();
	{
		MemoryContextSwitchTo(context);
		result->failed = 1;
		keep_report(result, 0, CopyErrorData());
		FlushErrorState();
	}
	PG_END_TRY();
	emit_log_hook = NULL;
	collecting = NULL;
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

uint64_t tenax_pg_warnings(const void *handle)
{
	return ((const struct tenax_pg_result *) handle)->count - 1;
}

static const struct tenax_pg_report *report_of(const void *handle, uint64_t report)
{
	return &((const struct tenax_pg_result *) handle)->reports[report];
}

uint64_t tenax_pg_len(const void *handle, uint64_t report, int32_t part)
{
	const char *text = report_of(handle, report)->parts[part];

	return text == NULL ? 0 : strlen(text);
}

void tenax_pg_copy(const void *handle, uint64_t report, int32_t part, uint8_t *out, size_t len)
{
	if (len != 0)
		memcpy(out, report_of(handle, report)->parts[part], len);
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

uint64_t tenax_pg_cursor(const void *handle, uint64_t report)
{
	int cursor = report_of(handle, report)->cursor;

	return cursor > 0 ? cursor : 0;
}

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "pg_query.h"
#include "pg_query_internal.h"
#include "pg_query_outfuncs.h"
#include "parser/parser.h"

enum part { TREE_OR_MESSAGE, SQLSTATE, DETAIL, HINT, PARTS };

struct tenax_pg_result {
	char *parts[PARTS];
	int cursor;
	int failed;
};

static char *copy_or_null(const char *text)
{
	return text == NULL ? NULL : strdup(text);
}

static char *sqlstate_text(int code)
{
	char text[6] = {0};

	for (int i = 0; i < 5; i++, code >>= 6)
		text[i] = PGUNSIXBIT(code);
	return strdup(text);
}

static void keep_error(struct tenax_pg_result *result)
{
	ErrorData *error = CopyErrorData();

	result->failed = 1;
	result->parts[TREE_OR_MESSAGE] = copy_or_null(error->message);
	result->parts[SQLSTATE] = sqlstate_text(error->sqlerrcode);
	result->parts[DETAIL] = copy_or_null(error->detail);
	result->parts[HINT] = copy_or_null(error->hint);
	result->cursor = error->cursorpos;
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

		result->parts[TREE_OR_MESSAGE] = copy_or_null(pg_query_nodes_to_json(tree));
	}
	PG_CATCH();
	{
		MemoryContextSwitchTo(context);
		keep_error(result);
		FlushErrorState();
	}
	PG_END_TRY();
	pg_query_exit_memory_context(context);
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

uint64_t tenax_pg_cursor(const void *handle)
{
	int cursor = ((const struct tenax_pg_result *) handle)->cursor;

	return cursor > 0 ? cursor : 0;
}

void tenax_pg_free(void *handle)
{
	struct tenax_pg_result *result = handle;

	for (int part = 0; part < PARTS; part++)
		free(result->parts[part]);
	free(result);
}

/*
 * libpg_query returns a struct of C pointers. These functions keep it on the C side and copy
 * its bytes into buffers that Blood owns, so Blood never reads through a raw pointer.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "pg_query.h"

/* NULL only when out of memory. Release with tenax_pg_free. */
void *tenax_pg_parse(const char *sql)
{
	PgQueryParseResult *result = malloc(sizeof *result);

	if (result != NULL)
		*result = pg_query_parse(sql);
	return result;
}

int32_t tenax_pg_failed(const void *handle)
{
	return ((const PgQueryParseResult *) handle)->error != NULL;
}

/* The error message if the parse failed, else the tree. */
static const char *payload(const void *handle)
{
	const PgQueryParseResult *result = handle;

	return result->error ? result->error->message : result->parse_tree;
}

uint64_t tenax_pg_len(const void *handle)
{
	return strlen(payload(handle));
}

void tenax_pg_copy(const void *handle, uint8_t *out, size_t len)
{
	if (len != 0)
		memcpy(out, payload(handle), len);
}

/* 1-based position of the error in characters, or 0. */
uint64_t tenax_pg_cursor(const void *handle)
{
	const PgQueryParseResult *result = handle;

	return result->error && result->error->cursorpos > 0 ? result->error->cursorpos : 0;
}

void tenax_pg_free(void *handle)
{
	PgQueryParseResult *result = handle;

	pg_query_free_parse_result(*result);
	free(result);
}

#define FDB_API_VERSION 800
#include <dlfcn.h>
#include <errno.h>
#include <foundationdb/fdb_c.h>
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/eventfd.h>
#include <sys/queue.h>
#include <unistd.h>

#define PLATFORM_ERROR 1500
#define LONGEST_PASSED_ON (1 << 20)

#define CLIENT_FUNCTIONS(EACH)                     \
	EACH(select_api_version_impl)              \
	EACH(setup_network)                        \
	EACH(run_network)                          \
	EACH(stop_network)                         \
	EACH(create_database_from_connection_string) \
	EACH(database_destroy)                     \
	EACH(database_create_transaction)          \
	EACH(future_set_callback)                  \
	EACH(future_destroy)                       \
	EACH(future_get_error)                     \
	EACH(future_get_int64)                     \
	EACH(future_get_key)                       \
	EACH(future_get_value)                     \
	EACH(future_get_keyvalue_array)            \
	EACH(transaction_destroy)                  \
	EACH(transaction_set_option)               \
	EACH(transaction_set_read_version)         \
	EACH(transaction_get_read_version)         \
	EACH(transaction_get)                      \
	EACH(transaction_get_range)                \
	EACH(transaction_get_approximate_size)     \
	EACH(transaction_set)                      \
	EACH(transaction_clear)                    \
	EACH(transaction_clear_range)              \
	EACH(transaction_atomic_op)                \
	EACH(transaction_add_conflict_range)       \
	EACH(transaction_watch)                    \
	EACH(transaction_commit)                   \
	EACH(transaction_get_committed_version)    \
	EACH(transaction_get_versionstamp)

static struct client_functions {
#define DECLARE(name) __typeof__(fdb_##name) *name;
	CLIENT_FUNCTIONS(DECLARE)
} fdb;

static FDBDatabase *database;
static pthread_t network;

enum kind { VALUE, ROWS, SIZE, VERSION, COMMIT, STAMP, CONFLICTS, CHANGE, METADATA };

struct inbox;

struct request {
	TAILQ_ENTRY(request) link;
	struct inbox *inbox;
	FDBFuture *future;
	uint64_t tag;
	int32_t kind;
	bool is_dropped;
	const uint8_t *bytes;
	int length;
	const FDBKeyValue *rows;
	int row_count;
};

TAILQ_HEAD(requests, request);

struct inbox {
	pthread_mutex_t lock;
	struct requests open;
	struct requests done;
	uint64_t callbacks;
	bool is_closed;
	int bell;
	FDBTransaction *transaction;
	FDBFuture *stamp;
};

struct finished {
	uint64_t tag;
	int64_t number;
	uint64_t bytes;
	uint64_t rows;
	int32_t kind;
	int32_t error;
	int32_t is_present;
	int32_t has_more;
};

static void *allocate(size_t size)
{
	void *memory = calloc(1, size);

	if (memory == NULL)
		abort();
	return memory;
}

static int as_int(uint32_t number)
{
	return number > INT_MAX ? INT_MAX : (int) number;
}

static int as_length(size_t size)
{
	return size > LONGEST_PASSED_ON ? LONGEST_PASSED_ON : (int) size;
}

bool tenax_fdb_load(const char *path)
{
	void *library = dlopen(path, RTLD_NOW | RTLD_LOCAL);
	struct client_functions found;

	if (library == NULL)
		return false;
#define LOOK_UP(name)                                                         \
	found.name = (__typeof__(fdb_##name) *) dlsym(library, "fdb_" #name); \
	if (found.name == NULL)                                               \
		return false;
	CLIENT_FUNCTIONS(LOOK_UP)
	if (fdb.run_network == NULL)
		fdb = found;
	return true;
}

static void *run_network(void *unused)
{
	(void) unused;
	if (fdb.run_network() != 0)
		abort();
	return NULL;
}

static void stop_network(void)
{
	if (fdb.stop_network() != 0)
		abort();
	pthread_join(network, NULL);
}

static bool start_network_without_signals(void)
{
	sigset_t every_signal, before;
	bool has_started;

	sigfillset(&every_signal);
	pthread_sigmask(SIG_SETMASK, &every_signal, &before);
	has_started = pthread_create(&network, NULL, run_network, NULL) == 0;
	pthread_sigmask(SIG_SETMASK, &before, NULL);
	return has_started;
}

int32_t tenax_fdb_start(const char *cluster)
{
	fdb_error_t error = fdb.select_api_version_impl(FDB_API_VERSION, FDB_API_VERSION);

	if (error == 0)
		error = fdb.setup_network();
	if (error != 0)
		return error;
	if (!start_network_without_signals())
		return PLATFORM_ERROR;
	error = fdb.create_database_from_connection_string(cluster, &database);
	if (error != 0)
		stop_network();
	return error;
}

void tenax_fdb_stop(void)
{
	fdb.database_destroy(database);
	stop_network();
}

static void ring(int bell)
{
	uint64_t one = 1;

	while (write(bell, &one, sizeof one) < 0)
		if (errno != EINTR)
			abort();
}

static void free_inbox(struct inbox *inbox)
{
	pthread_mutex_destroy(&inbox->lock);
	free(inbox);
}

static void on_ready(FDBFuture *future, void *argument)
{
	struct request *request = argument;
	struct inbox *inbox = request->inbox;
	bool is_last;

	(void) future;
	pthread_mutex_lock(&inbox->lock);
	inbox->callbacks--;
	if (request->is_dropped) {
		free(request);
	} else {
		bool was_empty = TAILQ_EMPTY(&inbox->done);

		TAILQ_REMOVE(&inbox->open, request, link);
		TAILQ_INSERT_TAIL(&inbox->done, request, link);
		if (was_empty)
			ring(inbox->bell);
	}
	is_last = inbox->is_closed && inbox->callbacks == 0;
	pthread_mutex_unlock(&inbox->lock);
	if (is_last)
		free_inbox(inbox);
}

static void expect(struct inbox *inbox, int32_t kind, uint64_t tag, FDBFuture *future)
{
	struct request *request = allocate(sizeof *request);

	request->inbox = inbox;
	request->future = future;
	request->tag = tag;
	request->kind = kind;
	pthread_mutex_lock(&inbox->lock);
	TAILQ_INSERT_TAIL(&inbox->open, request, link);
	inbox->callbacks++;
	pthread_mutex_unlock(&inbox->lock);
	if (fdb.future_set_callback(future, on_ready, request) != 0)
		on_ready(future, request);
}

struct inbox *tenax_fdb_open(void)
{
	int bell = eventfd(0, EFD_CLOEXEC | EFD_NONBLOCK);
	struct inbox *inbox;

	if (bell < 0)
		return NULL;
	inbox = allocate(sizeof *inbox);
	pthread_mutex_init(&inbox->lock, NULL);
	TAILQ_INIT(&inbox->open);
	TAILQ_INIT(&inbox->done);
	inbox->bell = bell;
	return inbox;
}

int32_t tenax_fdb_bell(const struct inbox *inbox)
{
	return inbox->bell;
}

int32_t tenax_fdb_begin(struct inbox *inbox, uint32_t timeout_ms, bool is_batch, bool reports_conflicts)
{
	int64_t timeout = timeout_ms == 0 ? 1 : as_int(timeout_ms);
	fdb_error_t error = fdb.database_create_transaction(database, &inbox->transaction);

	if (error == 0)
		error = fdb.transaction_set_option(inbox->transaction, FDB_TR_OPTION_TIMEOUT,
						   (const uint8_t *) &timeout, sizeof timeout);
	if (error == 0 && is_batch)
		error = fdb.transaction_set_option(inbox->transaction, FDB_TR_OPTION_PRIORITY_BATCH, NULL, 0);
	if (error == 0 && reports_conflicts)
		error = fdb.transaction_set_option(inbox->transaction, FDB_TR_OPTION_REPORT_CONFLICTING_KEYS, NULL,
						   0);
	return error;
}

static struct request *find(struct requests *requests, const uint64_t *tag)
{
	struct request *request;

	TAILQ_FOREACH(request, requests, link)
		if (tag == NULL || request->tag == *tag)
			return request;
	return NULL;
}

static bool drop_open(struct inbox *inbox, const uint64_t *tag)
{
	FDBFuture *future = NULL;
	struct request *request;

	pthread_mutex_lock(&inbox->lock);
	request = find(&inbox->open, tag);
	if (request != NULL) {
		future = request->future;
		request->is_dropped = true;
		TAILQ_REMOVE(&inbox->open, request, link);
	}
	pthread_mutex_unlock(&inbox->lock);
	if (future == NULL)
		return false;
	fdb.future_destroy(future);
	return true;
}

void tenax_fdb_free(struct request *request)
{
	fdb.future_destroy(request->future);
	free(request);
}

static bool drop_done(struct inbox *inbox, const uint64_t *tag)
{
	struct request *request;

	pthread_mutex_lock(&inbox->lock);
	request = find(&inbox->done, tag);
	if (request != NULL)
		TAILQ_REMOVE(&inbox->done, request, link);
	pthread_mutex_unlock(&inbox->lock);
	if (request == NULL)
		return false;
	tenax_fdb_free(request);
	return true;
}

static void drop_all(struct inbox *inbox, const uint64_t *tag)
{
	while (drop_open(inbox, tag))
		;
	while (drop_done(inbox, tag))
		;
}

void tenax_fdb_stop_requests(struct inbox *inbox, uint64_t tag)
{
	drop_all(inbox, &tag);
}

bool tenax_fdb_give_up(struct inbox *inbox, uint64_t *tag)
{
	struct request *request;

	pthread_mutex_lock(&inbox->lock);
	request = TAILQ_FIRST(&inbox->open);
	if (request != NULL)
		*tag = request->tag;
	pthread_mutex_unlock(&inbox->lock);
	return request != NULL && drop_open(inbox, tag);
}

bool tenax_fdb_empty(struct inbox *inbox)
{
	bool is_reusable;

	drop_all(inbox, NULL);
	if (inbox->stamp != NULL)
		fdb.future_destroy(inbox->stamp);
	if (inbox->transaction != NULL)
		fdb.transaction_destroy(inbox->transaction);
	inbox->stamp = NULL;
	inbox->transaction = NULL;
	pthread_mutex_lock(&inbox->lock);
	is_reusable = inbox->callbacks == 0;
	pthread_mutex_unlock(&inbox->lock);
	return is_reusable;
}

void tenax_fdb_close(struct inbox *inbox)
{
	bool is_unused;

	tenax_fdb_empty(inbox);
	pthread_mutex_lock(&inbox->lock);
	close(inbox->bell);
	inbox->is_closed = true;
	is_unused = inbox->callbacks == 0;
	pthread_mutex_unlock(&inbox->lock);
	if (is_unused)
		free_inbox(inbox);
}

bool tenax_fdb_has_requests(struct inbox *inbox)
{
	bool has_requests;

	pthread_mutex_lock(&inbox->lock);
	has_requests = !TAILQ_EMPTY(&inbox->open) || !TAILQ_EMPTY(&inbox->done);
	pthread_mutex_unlock(&inbox->lock);
	return has_requests;
}

static fdb_error_t read_result(struct request *request, struct finished *out)
{
	fdb_error_t error = fdb.future_get_error(request->future);

	if (error != 0)
		return error;
	switch (request->kind) {
	case VALUE:
	case METADATA:
		return fdb.future_get_value(request->future, &out->is_present, &request->bytes, &request->length);
	case STAMP:
		return fdb.future_get_key(request->future, &request->bytes, &request->length);
	case ROWS:
	case CONFLICTS:
		return fdb.future_get_keyvalue_array(request->future, &request->rows, &request->row_count,
						     &out->has_more);
	case SIZE:
	case VERSION:
		return fdb.future_get_int64(request->future, &out->number);
	case COMMIT:
		return fdb.transaction_get_committed_version(request->inbox->transaction, &out->number);
	default:
		return 0;
	}
}

struct request *tenax_fdb_next(struct inbox *inbox, struct finished *out)
{
	struct request *request;

	pthread_mutex_lock(&inbox->lock);
	request = TAILQ_FIRST(&inbox->done);
	if (request != NULL)
		TAILQ_REMOVE(&inbox->done, request, link);
	pthread_mutex_unlock(&inbox->lock);
	if (request == NULL)
		return NULL;
	*out = (struct finished){.tag = request->tag, .kind = request->kind};
	out->error = read_result(request, out);
	out->bytes = request->length;
	out->rows = request->row_count;
	for (int row = 0; row < request->row_count; row++)
		out->bytes += (uint64_t) request->rows[row].key_length + request->rows[row].value_length;
	return request;
}

static size_t append(uint8_t *out, size_t at, const uint8_t *bytes, int length)
{
	if (length > 0)
		memcpy(out + at, bytes, length);
	return at + length;
}

void tenax_fdb_copy_out(const struct request *request, uint8_t *bytes, size_t byte_count, uint64_t *ends,
			size_t end_count)
{
	size_t at = append(bytes, 0, request->bytes, request->length);

	(void) byte_count;
	(void) end_count;
	for (int row = 0; row < request->row_count; row++) {
		at = append(bytes, at, request->rows[row].key, request->rows[row].key_length);
		ends[2 * row] = at;
		at = append(bytes, at, request->rows[row].value, request->rows[row].value_length);
		ends[2 * row + 1] = at;
	}
}

void tenax_fdb_set_read_version(struct inbox *inbox, int64_t version)
{
	fdb.transaction_set_read_version(inbox->transaction, version);
}

void tenax_fdb_start_version(struct inbox *inbox)
{
	expect(inbox, VERSION, 0, fdb.transaction_get_read_version(inbox->transaction));
}

void tenax_fdb_start_get(struct inbox *inbox, uint64_t tag, const uint8_t *key, size_t key_size, bool is_snapshot)
{
	expect(inbox, VALUE, tag, fdb.transaction_get(inbox->transaction, key, as_length(key_size), is_snapshot));
}

void tenax_fdb_start_metadata(struct inbox *inbox)
{
	static const uint8_t key[] = "\xff" "/metadataVersion";

	expect(inbox, METADATA, 0, fdb.transaction_get(inbox->transaction, key, as_length(sizeof key - 1), 1));
}

void tenax_fdb_start_range(struct inbox *inbox, int32_t kind, uint64_t tag, const uint8_t *begin, size_t begin_size,
			   const uint8_t *end, size_t end_size, uint32_t max_rows, uint32_t max_bytes,
			   bool is_reverse, bool is_snapshot)
{
	expect(inbox, kind, tag,
	       fdb.transaction_get_range(inbox->transaction,
					 FDB_KEYSEL_FIRST_GREATER_OR_EQUAL(begin, as_length(begin_size)),
					 FDB_KEYSEL_FIRST_GREATER_OR_EQUAL(end, as_length(end_size)), as_int(max_rows),
					 as_int(max_bytes), FDB_STREAMING_MODE_EXACT, 0, is_snapshot, is_reverse));
}

void tenax_fdb_start_size(struct inbox *inbox, uint64_t tag)
{
	expect(inbox, SIZE, tag, fdb.transaction_get_approximate_size(inbox->transaction));
}

void tenax_fdb_start_watch(struct inbox *inbox, struct inbox *watcher, uint64_t tag, const uint8_t *key,
			   size_t key_size)
{
	expect(watcher, CHANGE, tag, fdb.transaction_watch(inbox->transaction, key, as_length(key_size)));
}

void tenax_fdb_start_commit(struct inbox *inbox)
{
	inbox->stamp = fdb.transaction_get_versionstamp(inbox->transaction);
	expect(inbox, COMMIT, 0, fdb.transaction_commit(inbox->transaction));
}

void tenax_fdb_start_stamp(struct inbox *inbox)
{
	FDBFuture *stamp = inbox->stamp;

	inbox->stamp = NULL;
	expect(inbox, STAMP, 0, stamp);
}

void tenax_fdb_set(struct inbox *inbox, const uint8_t *key, size_t key_size, const uint8_t *value, size_t value_size)
{
	fdb.transaction_set(inbox->transaction, key, as_length(key_size), value, as_length(value_size));
}

void tenax_fdb_clear(struct inbox *inbox, const uint8_t *key, size_t key_size)
{
	fdb.transaction_clear(inbox->transaction, key, as_length(key_size));
}

void tenax_fdb_clear_range(struct inbox *inbox, const uint8_t *begin, size_t begin_size, const uint8_t *end,
			   size_t end_size)
{
	fdb.transaction_clear_range(inbox->transaction, begin, as_length(begin_size), end, as_length(end_size));
}

void tenax_fdb_mutate(struct inbox *inbox, int32_t operation, const uint8_t *key, size_t key_size,
		      const uint8_t *operand, size_t operand_size)
{
	fdb.transaction_atomic_op(inbox->transaction, key, as_length(key_size), operand, as_length(operand_size),
				  (FDBMutationType) operation);
}

void tenax_fdb_add_conflict(struct inbox *inbox, bool is_write, const uint8_t *begin, size_t begin_size,
			    const uint8_t *end, size_t end_size)
{
	FDBConflictRangeType type = is_write ? FDB_CONFLICT_RANGE_TYPE_WRITE : FDB_CONFLICT_RANGE_TYPE_READ;

	if (fdb.transaction_add_conflict_range(inbox->transaction, begin, as_length(begin_size), end, as_length(end_size),
					       type) != 0)
		tenax_fdb_clear_range(inbox, begin, begin_size, end, end_size);
}

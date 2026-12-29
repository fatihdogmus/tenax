#define _GNU_SOURCE
#define FDB_API_VERSION 800
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <foundationdb/fdb_c.h>
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/eventfd.h>
#include <sys/mman.h>
#include <sys/queue.h>
#include <sys/sendfile.h>
#include <unistd.h>

#define PLATFORM_ERROR 1500
#define LONGEST_PASSED_ON (1 << 20)
#define MOST_CLIENTS 16
#define SHARE_ONE_THREAD 8
#define NEWEST_VERSION (-1)
#define COPIED_AT_ONCE (1 << 30)

#define CLIENT_FUNCTIONS(EACH)                     \
	EACH(select_api_version_impl)              \
	EACH(network_set_option)                   \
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
	EACH(future_get_string_array)              \
	EACH(transaction_destroy)                  \
	EACH(transaction_set_option)               \
	EACH(transaction_set_read_version)         \
	EACH(transaction_get_read_version)         \
	EACH(transaction_get)                      \
	EACH(transaction_get_range)                \
	EACH(transaction_get_approximate_size)     \
	EACH(transaction_get_addresses_for_key)    \
	EACH(transaction_get_estimated_range_size_bytes) \
	EACH(transaction_set)                      \
	EACH(transaction_clear)                    \
	EACH(transaction_clear_range)              \
	EACH(transaction_atomic_op)                \
	EACH(transaction_add_conflict_range)       \
	EACH(transaction_watch)                    \
	EACH(transaction_commit)                   \
	EACH(transaction_get_committed_version)    \
	EACH(transaction_get_versionstamp)

struct client_functions {
#define DECLARE(name) __typeof__(fdb_##name) *name;
	CLIENT_FUNCTIONS(DECLARE)
};

struct client {
	struct client_functions fdb;
	FDBDatabase *database;
	pthread_t network;
	atomic_uint transactions;
	atomic_int_least64_t oldest_version;
};

static struct client clients[MOST_CLIENTS];
static uint32_t client_count;

enum kind { VALUE, ROWS, SIZE, VERSION, COMMIT, STAMP, CONFLICTS, CHANGE, METADATA, HOLDERS };

struct inbox;

struct request {
	TAILQ_ENTRY(request) link;
	struct inbox *inbox;
	const struct client_functions *fdb;
	FDBFuture *future;
	uint64_t tag;
	int32_t kind;
	bool is_dropped;
	const uint8_t *bytes;
	int length;
	const FDBKeyValue *rows;
	int row_count;
	const char **strings;
	int string_count;
};

TAILQ_HEAD(requests, request);

struct inbox {
	pthread_mutex_t lock;
	struct requests open;
	struct requests done;
	uint64_t callbacks;
	uint64_t quiet_for;
	bool has_rung;
	bool is_closed;
	int bell;
	struct client *client;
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

static bool find_functions(const char *path, struct client_functions *found)
{
	void *library = dlopen(path, RTLD_NOW | RTLD_LOCAL);

	if (library == NULL)
		return false;
#define LOOK_UP(name)                                                          \
	found->name = (__typeof__(fdb_##name) *) dlsym(library, "fdb_" #name); \
	if (found->name == NULL)                                               \
		return false;
	CLIENT_FUNCTIONS(LOOK_UP)
	return true;
}

static int copy_in_memory(const char *path)
{
	int from = open(path, O_RDONLY | O_CLOEXEC);
	int copy = memfd_create("libfdb_c", MFD_CLOEXEC);
	ssize_t copied = -1;

	if (from >= 0 && copy >= 0)
		while ((copied = sendfile(copy, from, NULL, COPIED_AT_ONCE)) > 0)
			;
	if (from >= 0)
		close(from);
	if (copied == 0)
		return copy;
	if (copy >= 0)
		close(copy);
	return -1;
}

static bool find_functions_of_copies(const char *path, struct client_functions *found, uint32_t count)
{
	int copies[MOST_CLIENTS];
	uint32_t made = 0;
	bool has_all = true;

	while (has_all && made < count) {
		char name[sizeof "/proc/self/fd/" + 3 * sizeof(int)];

		copies[made] = copy_in_memory(path);
		if (copies[made] < 0)
			break;
		snprintf(name, sizeof name, "/proc/self/fd/%d", copies[made]);
		has_all = find_functions(name, &found[made]);
		made++;
	}
	has_all = has_all && made == count;
	while (made > 0)
		close(copies[--made]);
	return has_all;
}

bool tenax_fdb_load(const char *name, uint32_t threads)
{
	struct client_functions found[MOST_CLIENTS];
	Dl_info file;

	if (threads < 1 || threads > MOST_CLIENTS || !find_functions(name, &found[0]))
		return false;
	if (client_count > 0)
		return true;
	if (dladdr((void *) found[0].setup_network, &file) == 0)
		return false;
	if (!find_functions_of_copies(file.dli_fname, &found[1], threads - 1))
		return false;
	for (uint32_t at = 0; at < threads; at++) {
		clients[at].fdb = found[at];
		atomic_init(&clients[at].oldest_version, INT64_MAX);
	}
	client_count = threads;
	return true;
}

static void *run_network(void *argument)
{
	struct client *client = argument;

	if (client->fdb.run_network() != 0)
		abort();
	return NULL;
}

static void stop_network(struct client *client)
{
	if (client->fdb.stop_network() != 0)
		abort();
	pthread_join(client->network, NULL);
}

static bool start_network_without_signals(struct client *client)
{
	sigset_t every_signal, before;
	bool has_started;

	sigfillset(&every_signal);
	pthread_sigmask(SIG_SETMASK, &every_signal, &before);
	has_started = pthread_create(&client->network, NULL, run_network, client) == 0;
	pthread_sigmask(SIG_SETMASK, &before, NULL);
	return has_started;
}

static fdb_error_t set_knobs(struct client *client)
{
	static const char *const knobs[] = {"run_loop_profiling_interval=0", "grv_batch_timeout=0"};
	fdb_error_t error = 0;

	for (size_t at = 0; error == 0 && at < sizeof knobs / sizeof *knobs; at++)
		error = client->fdb.network_set_option(FDB_NET_OPTION_KNOB, (const uint8_t *) knobs[at],
						       as_length(strlen(knobs[at])));
	return error;
}

static fdb_error_t start_client(struct client *client, const char *cluster)
{
	fdb_error_t error = client->fdb.select_api_version_impl(FDB_API_VERSION, FDB_API_VERSION);

	if (error == 0)
		error = set_knobs(client);
	if (error == 0)
		error = client->fdb.setup_network();
	if (error != 0)
		return error;
	if (!start_network_without_signals(client))
		return PLATFORM_ERROR;
	error = client->fdb.create_database_from_connection_string(cluster, &client->database);
	if (error != 0)
		stop_network(client);
	return error;
}

static void stop_clients(uint32_t count)
{
	for (uint32_t at = 0; at < count; at++) {
		clients[at].fdb.database_destroy(clients[at].database);
		stop_network(&clients[at]);
	}
}

int32_t tenax_fdb_start(const char *cluster)
{
	for (uint32_t at = 0; at < client_count; at++) {
		fdb_error_t error = start_client(&clients[at], cluster);

		if (error != 0) {
			stop_clients(at);
			return error;
		}
	}
	return 0;
}

void tenax_fdb_stop(void)
{
	stop_clients(client_count);
}

static void note_version(struct client *client, int64_t version)
{
	int_least64_t oldest = atomic_load(&client->oldest_version);

	while (version < oldest && !atomic_compare_exchange_weak(&client->oldest_version, &oldest, version))
		;
}

static bool may_read_at(struct client *client, int64_t version)
{
	return version == NEWEST_VERSION || atomic_load(&client->oldest_version) <= version;
}

static struct client *client_with_room(int64_t version)
{
	struct client *least = NULL;

	for (uint32_t at = 0; at < client_count; at++) {
		struct client *client = &clients[at];

		if (!may_read_at(client, version))
			continue;
		if (atomic_load(&client->transactions) < SHARE_ONE_THREAD)
			return client;
		if (least == NULL || atomic_load(&client->transactions) < atomic_load(&least->transactions))
			least = client;
	}
	return least != NULL ? least : client_with_room(NEWEST_VERSION);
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
		TAILQ_REMOVE(&inbox->open, request, link);
		TAILQ_INSERT_TAIL(&inbox->done, request, link);
		if (inbox->quiet_for > 0)
			inbox->quiet_for--;
		if (!inbox->has_rung && inbox->quiet_for == 0) {
			inbox->has_rung = true;
			ring(inbox->bell);
		}
	}
	is_last = inbox->is_closed && inbox->callbacks == 0;
	pthread_mutex_unlock(&inbox->lock);
	if (is_last)
		free_inbox(inbox);
}

static void expect_from(const struct client_functions *fdb, struct inbox *inbox, int32_t kind, uint64_t tag,
			FDBFuture *future)
{
	struct request *request = allocate(sizeof *request);

	request->inbox = inbox;
	request->fdb = fdb;
	request->future = future;
	request->tag = tag;
	request->kind = kind;
	pthread_mutex_lock(&inbox->lock);
	TAILQ_INSERT_TAIL(&inbox->open, request, link);
	inbox->callbacks++;
	pthread_mutex_unlock(&inbox->lock);
	if (fdb->future_set_callback(future, on_ready, request) != 0)
		on_ready(future, request);
}

static const struct client_functions *of(const struct inbox *inbox)
{
	return &inbox->client->fdb;
}

static void expect(struct inbox *inbox, int32_t kind, uint64_t tag, FDBFuture *future)
{
	expect_from(of(inbox), inbox, kind, tag, future);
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

int32_t tenax_fdb_begin(struct inbox *inbox, int64_t version, uint32_t timeout_ms, bool is_batch,
			bool reports_conflicts)
{
	int64_t timeout = timeout_ms == 0 ? 1 : as_int(timeout_ms);
	struct client *client = client_with_room(version);
	const struct client_functions *fdb = &client->fdb;
	fdb_error_t error = fdb->database_create_transaction(client->database, &inbox->transaction);

	if (error != 0)
		return error;
	inbox->client = client;
	atomic_fetch_add(&client->transactions, 1);
	error = fdb->transaction_set_option(inbox->transaction, FDB_TR_OPTION_TIMEOUT, (const uint8_t *) &timeout,
					    sizeof timeout);
	if (error == 0 && is_batch)
		error = fdb->transaction_set_option(inbox->transaction, FDB_TR_OPTION_PRIORITY_BATCH, NULL, 0);
	if (error == 0 && reports_conflicts)
		error = fdb->transaction_set_option(inbox->transaction, FDB_TR_OPTION_REPORT_CONFLICTING_KEYS, NULL,
						    0);
	if (error == 0 && version != NEWEST_VERSION)
		fdb->transaction_set_read_version(inbox->transaction, version);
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
	const struct client_functions *fdb = NULL;
	FDBFuture *future = NULL;
	struct request *request;

	pthread_mutex_lock(&inbox->lock);
	request = find(&inbox->open, tag);
	if (request != NULL) {
		fdb = request->fdb;
		future = request->future;
		request->is_dropped = true;
		TAILQ_REMOVE(&inbox->open, request, link);
	}
	pthread_mutex_unlock(&inbox->lock);
	if (future == NULL)
		return false;
	fdb->future_destroy(future);
	return true;
}

void tenax_fdb_free(struct request *request)
{
	request->fdb->future_destroy(request->future);
	free(request);
}

void tenax_fdb_ring_after(struct inbox *inbox, uint64_t answers)
{
	pthread_mutex_lock(&inbox->lock);
	inbox->quiet_for = answers;
	pthread_mutex_unlock(&inbox->lock);
}

static struct request *take_done_if(struct inbox *inbox, const uint64_t *tag, const int32_t *kind)
{
	struct request *request;

	pthread_mutex_lock(&inbox->lock);
	TAILQ_FOREACH(request, &inbox->done, link)
		if ((tag == NULL || request->tag == *tag) && (kind == NULL || request->kind == *kind))
			break;
	if (request != NULL)
		TAILQ_REMOVE(&inbox->done, request, link);
	if (TAILQ_EMPTY(&inbox->done))
		inbox->has_rung = false;
	pthread_mutex_unlock(&inbox->lock);
	return request;
}

static bool drop_done(struct inbox *inbox, const uint64_t *tag)
{
	struct request *request = take_done_if(inbox, tag, NULL);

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
		of(inbox)->future_destroy(inbox->stamp);
	if (inbox->transaction != NULL) {
		of(inbox)->transaction_destroy(inbox->transaction);
		atomic_fetch_sub(&inbox->client->transactions, 1);
	}
	inbox->stamp = NULL;
	inbox->transaction = NULL;
	pthread_mutex_lock(&inbox->lock);
	inbox->quiet_for = 0;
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
	const struct client_functions *fdb = request->fdb;
	fdb_error_t error = fdb->future_get_error(request->future);

	if (error != 0)
		return error;
	switch (request->kind) {
	case VALUE:
	case METADATA:
		return fdb->future_get_value(request->future, &out->is_present, &request->bytes, &request->length);
	case STAMP:
		return fdb->future_get_key(request->future, &request->bytes, &request->length);
	case ROWS:
	case CONFLICTS:
		return fdb->future_get_keyvalue_array(request->future, &request->rows, &request->row_count,
						     &out->has_more);
	case SIZE:
		return fdb->future_get_int64(request->future, &out->number);
	case HOLDERS:
		return fdb->future_get_string_array(request->future, &request->strings, &request->string_count);
	case VERSION:
		error = fdb->future_get_int64(request->future, &out->number);
		if (error == 0)
			note_version(request->inbox->client, out->number);
		return error;
	case COMMIT:
		return fdb->transaction_get_committed_version(request->inbox->transaction, &out->number);
	default:
		return 0;
	}
}

static struct request *read_out(struct request *request, struct finished *out)
{
	if (request == NULL)
		return NULL;
	*out = (struct finished){.tag = request->tag, .kind = request->kind};
	out->error = read_result(request, out);
	out->bytes = request->length;
	out->rows = request->row_count;
	if (request->kind == HOLDERS) {
		if (out->error == 0) {
			out->rows = (uint64_t) request->string_count;
			for (int row = 0; row < request->string_count; row++)
				out->bytes += (uint64_t) strlen(request->strings[row]);
		}
	} else {
		for (int row = 0; row < request->row_count; row++)
			out->bytes += (uint64_t) request->rows[row].key_length + request->rows[row].value_length;
	}
	return request;
}

struct request *tenax_fdb_next(struct inbox *inbox, struct finished *out)
{
	return read_out(take_done_if(inbox, NULL, NULL), out);
}

struct request *tenax_fdb_next_of(struct inbox *inbox, int32_t kind, struct finished *out)
{
	return read_out(take_done_if(inbox, NULL, &kind), out);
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
	for (int row = 0; row < request->string_count; row++) {
		const char *string = request->strings[row];

		at = append(bytes, at, (const uint8_t *) string, (int) strlen(string));
		ends[2 * row] = at;
		ends[2 * row + 1] = at;
	}
}

void tenax_fdb_start_version(struct inbox *inbox)
{
	expect(inbox, VERSION, 0, of(inbox)->transaction_get_read_version(inbox->transaction));
}

void tenax_fdb_start_get(struct inbox *inbox, uint64_t tag, const uint8_t *key, size_t key_size, bool is_snapshot)
{
	expect(inbox, VALUE, tag, of(inbox)->transaction_get(inbox->transaction, key, as_length(key_size), is_snapshot));
}

void tenax_fdb_start_metadata(struct inbox *inbox)
{
	static const uint8_t key[] = "\xff" "/metadataVersion";

	expect(inbox, METADATA, 0, of(inbox)->transaction_get(inbox->transaction, key, as_length(sizeof key - 1), 1));
}

void tenax_fdb_start_range(struct inbox *inbox, int32_t kind, uint64_t tag, const uint8_t *begin, size_t begin_size,
			   const uint8_t *end, size_t end_size, uint32_t max_rows, uint32_t max_bytes,
			   bool is_reverse, bool is_snapshot)
{
	expect(inbox, kind, tag,
	       of(inbox)->transaction_get_range(inbox->transaction,
					 FDB_KEYSEL_FIRST_GREATER_OR_EQUAL(begin, as_length(begin_size)),
					 FDB_KEYSEL_FIRST_GREATER_OR_EQUAL(end, as_length(end_size)), as_int(max_rows),
					 as_int(max_bytes), FDB_STREAMING_MODE_EXACT, 0, is_snapshot, is_reverse));
}

void tenax_fdb_start_size(struct inbox *inbox, uint64_t tag)
{
	expect(inbox, SIZE, tag, of(inbox)->transaction_get_approximate_size(inbox->transaction));
}

void tenax_fdb_start_holders(struct inbox *inbox, uint64_t tag, const uint8_t *key, size_t key_size)
{
	expect(inbox, HOLDERS, tag,
	       of(inbox)->transaction_get_addresses_for_key(inbox->transaction, key, as_length(key_size)));
}

void tenax_fdb_start_span_size(struct inbox *inbox, uint64_t tag, const uint8_t *begin, size_t begin_size,
			       const uint8_t *end, size_t end_size)
{
	expect(inbox, SIZE, tag,
	       of(inbox)->transaction_get_estimated_range_size_bytes(inbox->transaction, begin, as_length(begin_size), end,
								     as_length(end_size)));
}

void tenax_fdb_start_watch(struct inbox *inbox, struct inbox *watcher, uint64_t tag, const uint8_t *key,
			   size_t key_size)
{
	expect_from(of(inbox), watcher, CHANGE, tag,
		    of(inbox)->transaction_watch(inbox->transaction, key, as_length(key_size)));
}

void tenax_fdb_start_commit(struct inbox *inbox)
{
	inbox->stamp = of(inbox)->transaction_get_versionstamp(inbox->transaction);
	expect(inbox, COMMIT, 0, of(inbox)->transaction_commit(inbox->transaction));
}

void tenax_fdb_start_stamp(struct inbox *inbox)
{
	FDBFuture *stamp = inbox->stamp;

	inbox->stamp = NULL;
	expect(inbox, STAMP, 0, stamp);
}

void tenax_fdb_set(struct inbox *inbox, const uint8_t *key, size_t key_size, const uint8_t *value, size_t value_size)
{
	of(inbox)->transaction_set(inbox->transaction, key, as_length(key_size), value, as_length(value_size));
}

void tenax_fdb_clear(struct inbox *inbox, const uint8_t *key, size_t key_size)
{
	of(inbox)->transaction_clear(inbox->transaction, key, as_length(key_size));
}

void tenax_fdb_clear_range(struct inbox *inbox, const uint8_t *begin, size_t begin_size, const uint8_t *end,
			   size_t end_size)
{
	of(inbox)->transaction_clear_range(inbox->transaction, begin, as_length(begin_size), end, as_length(end_size));
}

void tenax_fdb_mutate(struct inbox *inbox, int32_t operation, const uint8_t *key, size_t key_size,
		      const uint8_t *operand, size_t operand_size)
{
	of(inbox)->transaction_atomic_op(inbox->transaction, key, as_length(key_size), operand, as_length(operand_size),
				  (FDBMutationType) operation);
}

void tenax_fdb_add_conflict(struct inbox *inbox, bool is_write, const uint8_t *begin, size_t begin_size,
			    const uint8_t *end, size_t end_size)
{
	FDBConflictRangeType type = is_write ? FDB_CONFLICT_RANGE_TYPE_WRITE : FDB_CONFLICT_RANGE_TYPE_READ;

	if (of(inbox)->transaction_add_conflict_range(inbox->transaction, begin, as_length(begin_size), end, as_length(end_size),
					       type) != 0)
		tenax_fdb_clear_range(inbox, begin, begin_size, end, end_size);
}

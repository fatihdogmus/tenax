// What Blood cannot do itself: own the network thread, hold the completion queue that FDB's
// callbacks push to, and copy bytes out of memory that libfdb_c owns.
#define _GNU_SOURCE
#define FDB_API_VERSION 800
#include <errno.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/eventfd.h>
#include <unistd.h>

// A relative path, because a Blood manifest accepts no include folder outside its package.
#include "../../third_party/fdb/include/foundationdb/fdb_c.h"

static pthread_t network_thread;
static fdb_error_t network_result;

static void *run_network(void *unused) {
    (void)unused;
    network_result = fdb_run_network();
    return NULL;
}

// Once per process: libfdb_c cannot start its network again after a stop.
fdb_error_t tfdb_network_start(void) {
    fdb_error_t error = fdb_select_api_version(FDB_API_VERSION);
    if (error == 0) error = fdb_setup_network();
    if (error != 0) return error;
    return pthread_create(&network_thread, NULL, run_network, NULL) == 0 ? 0 : 4100;
}

// Returns only when the network thread is gone, so no callback can run afterwards.
fdb_error_t tfdb_network_stop(void) {
    fdb_error_t error = fdb_stop_network();
    if (error != 0) return error;
    pthread_join(network_thread, NULL);
    return network_result;
}

// A lost signal would leave a task waiting forever, so a failure ends the process.
static void signal_eventfd(int fd) {
    uint64_t one = 1;
    while (write(fd, &one, sizeof one) < 0) {
        if (errno != EINTR) abort();
    }
}

// Completion queue: callbacks push tokens, one Blood task takes them in batches. Each waiting slot
// has at most one token in the queue, so a ring as large as the slot table never overflows.
static struct {
    pthread_mutex_t lock;
    uint64_t *tokens;
    size_t capacity;
    size_t head;
    size_t count;
    int fd;
} queue = {.lock = PTHREAD_MUTEX_INITIALIZER, .fd = -1};

// Opens the queue and returns the eventfd that becomes readable when it is not empty, or -1.
int tfdb_queue_open(size_t capacity) {
    queue.tokens = calloc(capacity, sizeof *queue.tokens);
    queue.capacity = capacity;
    queue.head = queue.count = 0;
    queue.fd = queue.tokens ? eventfd(0, EFD_CLOEXEC | EFD_NONBLOCK) : -1;
    return queue.fd;
}

// Takes the lock so that a callback which already pushed is done with the eventfd.
void tfdb_queue_close(void) {
    pthread_mutex_lock(&queue.lock);
    close(queue.fd);
    free(queue.tokens);
    queue.tokens = NULL;
    queue.fd = -1;
    pthread_mutex_unlock(&queue.lock);
}

void tfdb_queue_push(uint64_t token) {
    pthread_mutex_lock(&queue.lock);
    if (queue.count == queue.capacity) abort();
    int was_empty = queue.count == 0;
    queue.tokens[(queue.head + queue.count) % queue.capacity] = token;
    queue.count++;
    if (was_empty) signal_eventfd(queue.fd);
    pthread_mutex_unlock(&queue.lock);
}

// Moves up to `capacity` tokens to `out`. Take until it returns 0 before waiting on the eventfd.
size_t tfdb_queue_take(uint64_t *out, size_t capacity) {
    pthread_mutex_lock(&queue.lock);
    size_t taken = queue.count < capacity ? queue.count : capacity;
    for (size_t i = 0; i < taken; i++) out[i] = queue.tokens[(queue.head + i) % queue.capacity];
    if (taken > 0) queue.head = (queue.head + taken) % queue.capacity;
    queue.count -= taken;
    pthread_mutex_unlock(&queue.lock);
    return taken;
}

static void push_when_ready(FDBFuture *future, void *token) {
    (void)future;
    tfdb_queue_push((uint64_t)(uintptr_t)token);
}

fdb_error_t tfdb_ready_to_queue(FDBFuture *future, uint64_t token) {
    return fdb_future_set_callback(future, push_when_ready, (void *)(uintptr_t)token);
}

static void signal_when_ready(FDBFuture *future, void *fd) {
    (void)future;
    signal_eventfd((int)(intptr_t)fd);
}

fdb_error_t tfdb_ready_to_eventfd(FDBFuture *future, int fd) {
    return fdb_future_set_callback(future, signal_when_ready, (void *)(intptr_t)fd);
}

// Copies the value of a finished `get` to `out` as far as it fits. `length` is the full length, or
// -1 when the key does not exist.
fdb_error_t tfdb_future_value(FDBFuture *future, uint8_t *out, size_t capacity, int64_t *length) {
    fdb_bool_t present = 0;
    const uint8_t *value = NULL;
    int size = 0;
    fdb_error_t error = fdb_future_get_value(future, &present, &value, &size);
    if (error != 0) return error;
    *length = present ? size : -1;
    if (present && size > 0 && capacity > 0) {
        memcpy(out, value, (size_t)size < capacity ? (size_t)size : capacity);
    }
    return 0;
}

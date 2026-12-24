// Runs Blood code as an external workload inside FoundationDB's simulator (`fdbserver -r simulation`).
//
// The simulator has one thread, so a workload may never block. Tenax's engine is written in direct
// style: `KvStore.get` returns a value. This shim compares ways to join the two. In each of them Blood
// posts a request and is suspended, the simulator's own stack makes the FoundationDB call, and the
// future's callback resumes Blood with the result:
//
//   fiber             each Blood node has its own stack and its own copy of the library's
//                     thread-local block, swapped on every switch
//   fiber_shared_tls  the same without the thread-local swap; unsafe, here to show why
//   thread            each Blood node has its own OS thread, handed control strictly in turn
//   machine           no second stack: Blood is a state machine called once per result
//
// Everything runs strictly one at a time, so plain globals need no locks.
#define _GNU_SOURCE
#define FDB_API_VERSION 800

#include <dlfcn.h>
#include <link.h>
#include <pthread.h>
#include <semaphore.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <ucontext.h>

#include <foundationdb/fdb_c.h>
#include <foundationdb/CWorkload.h>

// Written by `blood build --emit-header`: the Blood exports and the runtime's trap record.
#include "tenax_sim.h"

typedef fdb_ffi_sim_SimConfig SimConfig;
typedef fdb_ffi_sim_SimMachine SimMachine;

// FNV-1a's starting value.
#define EMPTY_HASH 0xcbf29ce484222325u

#define CALL(object, method, ...) (object).vt->method((object).inner, ##__VA_ARGS__)

enum { STACK_BYTES = 1 << 20, GUARD_BYTES = 4096 };
enum { ERROR_OPERATION_CANCELLED = 1101, ERROR_CLIENT_INVALID_OPERATION = 2000 };

enum Phase { PHASE_SETUP = 0, PHASE_START = 1, PHASE_CHECK = 2 };

// Must match the `OP_*` constants in sim_workload.blood.
enum Operation {
	OP_DONE = 0,
	OP_BEGIN = 1,
	OP_GET = 2,
	OP_SET = 3,
	OP_COMMIT = 4,
	OP_ROLLBACK = 5,
	OP_SLEEP = 6,
	OP_EVENT = 7,
};

enum Bridge { BRIDGE_FIBER, BRIDGE_FIBER_SHARED_TLS, BRIDGE_THREAD, BRIDGE_MACHINE };
static const char* const BRIDGE_NAMES[] = { "fiber", "fiber_shared_tls", "thread", "machine" };

// Must match the `FAULT_*` constants in sim_workload.blood.
static const char* const FAULT_NAMES[] = { "none", "clock", "trap", "overflow" };

// In the order of the `METRIC_*` constants in sim_workload.blood.
enum { METRIC_COUNT = 5 };
static const char* const METRIC_NAMES[METRIC_COUNT] = {
	"Transfers", "Conflicts", "OtherRetries", "UnknownResults", "RecoveredCommits",
};

typedef struct Workload Workload;
typedef struct Node Node;

// The callback's parameter. It outlives the node, because a cancelled future may still call back.
typedef struct Waiter {
	Node* node;
} Waiter;

typedef struct Request {
	uint32_t operation;
	uint64_t transaction;
	const uint8_t* key;
	size_t key_length;
	const uint8_t* value;
	size_t value_length;
	double seconds;
} Request;

// One Blood instance: a simulated SQL node with its own stack, thread or state machine.
struct Node {
	Workload* workload;
	Node* next;
	SimConfig config;
	bool finished;
	bool killed;

	Request request;
	int32_t error;
	bool present;
	uint8_t* data;
	size_t data_length;

	FDBTransaction* transaction; // created once and reset between uses, see `start_phase`
	bool transaction_open;
	FDBFuture* pending;
	Waiter* waiter;

	int32_t status;
	int32_t trap_code;
	char trap_message[1024];

	ucontext_t context;
	uint8_t* stack;
	uint8_t* thread_locals;

	pthread_t thread;
	sem_t resume;
	sem_t suspended;

	SimMachine machine;
};

struct Workload {
	FDBWorkloadContext context;
	enum Bridge bridge;
	SimConfig config;
	FDBPromise done;
	Node* nodes;
	uint32_t running;
	bool failed;
	double metrics[METRIC_COUNT];
};

// The node whose Blood code is running, or null while only the simulator runs.
static Node* current;
static Node* last_resumed;

// Totals over every client in the process, printed when the last workload is freed.
static struct Totals {
	uint32_t live_workloads;
	uint64_t events;
	uint64_t event_hash;
	uint64_t resumes;
	uint64_t interleaved_resumes;
	uint32_t suspended;
	uint32_t suspended_peak;
	uint32_t traps;
	uint32_t killed_while_suspended;
} totals = { .event_hash = EMPTY_HASH };

// ---------------------------------------------------------------------------------------------
// Thread-local block of this shared library
// ---------------------------------------------------------------------------------------------

// Blood's runtime keeps the trap target, export frames, arena position and allocator caches in
// thread-local variables. Fibers share one thread, so each needs its own copy of the whole block.
static struct {
	uint8_t* live;
	const uint8_t* initial;
	size_t initial_size;
	size_t size;
} thread_local_block;

static uint8_t* simulator_thread_locals;

static int find_thread_local_block(struct dl_phdr_info* info, size_t info_size, void* unused) {
	(void)info_size;
	(void)unused;
	uintptr_t inside = (uintptr_t)&find_thread_local_block;
	const ElfW(Phdr)* thread_locals = NULL;
	bool is_this_library = false;
	for (int i = 0; i < info->dlpi_phnum; i++) {
		const ElfW(Phdr)* header = &info->dlpi_phdr[i];
		uintptr_t start = info->dlpi_addr + header->p_vaddr;
		if (header->p_type == PT_LOAD && inside >= start && inside < start + header->p_memsz)
			is_this_library = true;
		if (header->p_type == PT_TLS)
			thread_locals = header;
	}
	if (!is_this_library || !thread_locals)
		return 0;
	thread_local_block.live = info->dlpi_tls_data;
	thread_local_block.initial = (const uint8_t*)(info->dlpi_addr + thread_locals->p_vaddr);
	thread_local_block.initial_size = thread_locals->p_filesz;
	thread_local_block.size = thread_locals->p_memsz;
	return 1;
}

static void prepare_thread_local_block(void) {
	if (thread_local_block.live)
		return;
	// Reading one thread-local makes the loader allocate this thread's block.
	(void)blood_last_trap_code();
	dl_iterate_phdr(find_thread_local_block, NULL);
	if (!thread_local_block.live) {
		fprintf(stderr, "tenax_sim: cannot find the library's thread-local block\n");
		abort();
	}
	simulator_thread_locals = malloc(thread_local_block.size);
}

// ---------------------------------------------------------------------------------------------
// Suspending and resuming Blood
// ---------------------------------------------------------------------------------------------

static ucontext_t simulator_context;

static void suspend_blood(Node* node) {
	if (node->workload->bridge == BRIDGE_THREAD) {
		sem_post(&node->suspended);
		while (sem_wait(&node->resume)) {
		}
	} else {
		swapcontext(&node->context, &simulator_context);
	}
}

// Runs one phase in Blood, then records a trap while this stack's thread-locals are still current.
static void run_blood(Node* node) {
	node->status = tnx_sim_node_main(&node->config);
	node->trap_code = blood_last_trap_code();
	if (node->trap_code)
		snprintf(node->trap_message, sizeof(node->trap_message), "%s", blood_last_trap_msg());
	blood_thread_leave();
	node->finished = true;
}

static void fiber_main(void) {
	Node* node = current;
	run_blood(node);
	swapcontext(&node->context, &simulator_context);
}

static void* thread_main(void* parameter) {
	Node* node = parameter;
	while (sem_wait(&node->resume)) {
	}
	run_blood(node);
	sem_post(&node->suspended);
	return NULL;
}

static void run_fiber(Node* node) {
	bool swap = node->workload->bridge == BRIDGE_FIBER;
	if (swap) {
		memcpy(simulator_thread_locals, thread_local_block.live, thread_local_block.size);
		memcpy(thread_local_block.live, node->thread_locals, thread_local_block.size);
	}
	swapcontext(&simulator_context, &node->context);
	if (swap) {
		memcpy(node->thread_locals, thread_local_block.live, thread_local_block.size);
		memcpy(thread_local_block.live, simulator_thread_locals, thread_local_block.size);
	}
}

static void run_machine(Node* node) {
	SimMachine* machine = &node->machine;
	uint32_t operation = tnx_sim_machine_step(machine, node->error, node->present, node->data, node->data_length);
	node->trap_code = blood_last_trap_code();
	if (node->trap_code)
		snprintf(node->trap_message, sizeof(node->trap_message), "%s", blood_last_trap_msg());
	node->request = (Request){
		.operation = operation,
		.key = machine->key,
		.key_length = machine->key_length,
		.value = machine->value,
		.value_length = machine->value_length,
		.seconds = machine->seconds,
	};
	node->status = machine->status;
	node->finished = operation == OP_DONE;
}

// Gives control to Blood until it posts its next request or finishes.
static void resume_blood(Node* node) {
	totals.resumes++;
	if (last_resumed != node)
		totals.interleaved_resumes++;
	last_resumed = node;
	current = node;
	switch (node->workload->bridge) {
	case BRIDGE_FIBER:
	case BRIDGE_FIBER_SHARED_TLS:
		run_fiber(node);
		break;
	case BRIDGE_THREAD:
		sem_post(&node->resume);
		while (sem_wait(&node->suspended)) {
		}
		break;
	case BRIDGE_MACHINE:
		run_machine(node);
		break;
	}
	current = NULL;
}

// ---------------------------------------------------------------------------------------------
// Requests, served on the simulator's stack
// ---------------------------------------------------------------------------------------------

static void require(fdb_error_t error, const char* call) {
	if (!error)
		return;
	fprintf(stderr, "tenax_sim: %s: %s\n", call, fdb_get_error(error));
	abort();
}

static void hash_bytes(const void* bytes, size_t length) {
	const uint8_t* cursor = bytes;
	for (size_t i = 0; i < length; i++)
		totals.event_hash = (totals.event_hash ^ cursor[i]) * 0x100000001b3u;
}

// Adds one step of a node to the hash: who, when (simulated time), what, and with which bytes.
static void hash_step(Node* node, uint32_t operation, const uint8_t* bytes, size_t length) {
	double now = CALL(node->workload->context, now);
	hash_bytes(&node->config.client, sizeof(node->config.client));
	hash_bytes(&node->config.node, sizeof(node->config.node));
	hash_bytes(&now, sizeof(now));
	hash_bytes(&operation, sizeof(operation));
	hash_bytes(&length, sizeof(length));
	hash_bytes(bytes, length);
	totals.events++;
}

static void record_event(Node* node, const uint8_t* text, size_t length) {
	double now = CALL(node->workload->context, now);
	hash_step(node, OP_EVENT, text, length);
	if (node->config.print_events)
		printf("event %.6f %u.%u %.*s\n", now, node->config.client, node->config.node, (int)length, (const char*)text);
}

static void end_transaction(Node* node) {
	if (node->transaction_open)
		fdb_transaction_reset(node->transaction);
	node->transaction_open = false;
}

static void drop_data(Node* node) {
	free(node->data);
	node->data = NULL;
	node->data_length = 0;
	node->present = false;
}

static void finish_request(Node* node, FDBFuture* future) {
	node->error = fdb_future_get_error(future);
	if (!node->error && node->request.operation == OP_GET) {
		fdb_bool_t present;
		const uint8_t* value;
		int length;
		node->error = fdb_future_get_value(future, &present, &value, &length);
		if (!node->error && present) {
			node->present = true;
			node->data_length = (size_t)length;
			node->data = malloc(node->data_length + 1);
			memcpy(node->data, value, node->data_length);
		}
	}
	fdb_future_destroy(future);
	hash_step(node, (uint32_t)node->error, node->data, node->data_length);
	if (node->request.operation == OP_COMMIT)
		end_transaction(node);
}

static void run_node(Node* node);

static void on_ready(FDBFuture* future, void* parameter) {
	Waiter* waiter = parameter;
	Node* node = waiter->node;
	free(waiter);
	if (!node)
		return; // the node was killed, which also destroyed the future
	node->waiter = NULL;
	node->pending = NULL;
	totals.suspended--;
	finish_request(node, future);
	run_node(node);
}

// Starts the posted request. Returns whether the node now waits for a future.
static bool start_request(Node* node) {
	const Request* request = &node->request;
	FDBFuture* future = NULL;
	node->error = 0;
	drop_data(node);
	if (request->operation != OP_EVENT) {
		hash_step(node, request->operation, request->key, request->key_length);
		hash_bytes(request->value, request->value_length);
		hash_bytes(&request->seconds, sizeof(request->seconds));
	}

	bool uses_transaction = request->operation >= OP_GET && request->operation <= OP_COMMIT;
	bool wrong_handle = node->workload->bridge != BRIDGE_MACHINE && uses_transaction &&
	                    request->transaction != (uint64_t)(uintptr_t)node->transaction;
	if (uses_transaction && (!node->transaction_open || wrong_handle)) {
		node->error = ERROR_CLIENT_INVALID_OPERATION;
		return false;
	}

	switch (request->operation) {
	case OP_BEGIN:
		if (node->transaction_open)
			node->error = ERROR_CLIENT_INVALID_OPERATION;
		node->transaction_open = true;
		return false;
	case OP_GET:
		future = fdb_transaction_get(node->transaction, request->key, (int)request->key_length, 0);
		break;
	case OP_SET:
		fdb_transaction_set(node->transaction,
		                    request->key,
		                    (int)request->key_length,
		                    request->value,
		                    (int)request->value_length);
		return false;
	case OP_COMMIT:
		future = fdb_transaction_commit(node->transaction);
		break;
	case OP_ROLLBACK:
		end_transaction(node);
		return false;
	case OP_SLEEP:
		future = CALL(node->workload->context, delay, request->seconds);
		break;
	case OP_EVENT:
		record_event(node, request->key, request->key_length);
		return false;
	default:
		node->error = ERROR_CLIENT_INVALID_OPERATION;
		return false;
	}

	// A future that is already set would call back from inside `fdb_future_set_callback`.
	if (fdb_future_is_ready(future)) {
		finish_request(node, future);
		return false;
	}
	node->pending = future;
	node->waiter = malloc(sizeof(Waiter));
	node->waiter->node = node;
	totals.suspended++;
	if (totals.suspended > totals.suspended_peak)
		totals.suspended_peak = totals.suspended;
	require(fdb_future_set_callback(future, on_ready, node->waiter), "fdb_future_set_callback");
	return true;
}

// ---------------------------------------------------------------------------------------------
// Node and phase lifecycle
// ---------------------------------------------------------------------------------------------

static Node* create_node(Workload* workload, FDBDatabase* database, enum Phase phase, uint32_t index) {
	Node* node = calloc(1, sizeof(Node));
	node->workload = workload;
	require(fdb_database_create_transaction(database, &node->transaction), "fdb_database_create_transaction");
	node->config = workload->config;
	node->config.phase = phase;
	node->config.node = index;
	node->config.seed = ((uint64_t)CALL(workload->context, rnd) << 32) | CALL(workload->context, rnd);
	node->next = workload->nodes;
	workload->nodes = node;

	switch (workload->bridge) {
	case BRIDGE_FIBER:
		prepare_thread_local_block();
		node->thread_locals = calloc(1, thread_local_block.size);
		memcpy(node->thread_locals, thread_local_block.initial, thread_local_block.initial_size);
		// fall through
	case BRIDGE_FIBER_SHARED_TLS:
		node->stack =
		    mmap(NULL, STACK_BYTES, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_STACK, -1, 0);
		if (node->stack == MAP_FAILED || mprotect(node->stack, GUARD_BYTES, PROT_NONE)) {
			perror("tenax_sim: fiber stack");
			abort();
		}
		getcontext(&node->context);
		node->context.uc_stack.ss_sp = node->stack;
		node->context.uc_stack.ss_size = STACK_BYTES;
		node->context.uc_link = NULL;
		makecontext(&node->context, fiber_main, 0);
		break;
	case BRIDGE_THREAD:
		sem_init(&node->resume, 0, 0);
		sem_init(&node->suspended, 0, 0);
		if (pthread_create(&node->thread, NULL, thread_main, node)) {
			perror("tenax_sim: pthread_create");
			abort();
		}
		break;
	case BRIDGE_MACHINE:
		node->machine.config = node->config;
		break;
	}
	return node;
}

static void destroy_node(Node* node) {
	if (last_resumed == node)
		last_resumed = NULL;
	fdb_transaction_destroy(node->transaction);
	drop_data(node);
	if (node->stack)
		munmap(node->stack, STACK_BYTES);
	free(node->thread_locals);
	if (node->workload->bridge == BRIDGE_THREAD) {
		pthread_join(node->thread, NULL);
		sem_destroy(&node->resume);
		sem_destroy(&node->suspended);
	}
	free(node);
}

static void destroy_nodes(Workload* workload) {
	while (workload->nodes) {
		Node* node = workload->nodes;
		workload->nodes = node->next;
		destroy_node(node);
	}
}

static void trace_node(Node* node, FDBSeverity severity, const char* name, const char* message) {
	char client[32];
	char index[32];
	snprintf(client, sizeof(client), "%u", node->config.client);
	snprintf(index, sizeof(index), "%u", node->config.node);
	FDBStringPair details[] = {
		{ .key = "Client", .val = client },
		{ .key = "Node", .val = index },
		{ .key = "Message", .val = message },
	};
	CALL(node->workload->context, trace, severity, name, details, 3);
	printf("%s client=%s node=%s %s\n", name, client, index, message);
}

static void finish_phase(Workload* workload) {
	FDBPromise done = workload->done;
	workload->done = (FDBPromise){ 0 };
	destroy_nodes(workload);
	CALL(done, send, !workload->failed);
	CALL(done, free);
}

// Runs a node until it waits for a future or finishes.
static void run_node(Node* node) {
	do {
		resume_blood(node);
		if (node->trap_code) {
			totals.traps++;
			trace_node(node, FDBSeverity_Error, "TenaxSimTrap", node->trap_message);
			node->finished = true;
			node->status = 1;
		}
		if (node->finished) {
			Workload* workload = node->workload;
			end_transaction(node);
			if (node->status)
				workload->failed = true;
			if (--workload->running == 0)
				finish_phase(workload);
			return;
		}
	} while (!start_request(node));
}

// `database` may only be used until this function returns. FoundationDB 8.0.1 means to keep it alive
// until `done` is sent, but it drops the future of the coroutine that should do so, which cancels it
// (`keepAlive` in fdbserver/workloads/ExternalWorkload.cpp). A transaction holds its own reference to
// the database, so each node gets its transaction here and resets it after every use.
static void start_phase(OpaqueWorkload* opaque, FDBDatabase* database, FDBPromise done, enum Phase phase) {
	Workload* workload = (Workload*)opaque;
	// Every client runs its nodes in the start phase; client 0 alone fills and checks the data.
	uint32_t count = phase == PHASE_START ? workload->config.nodes : (workload->config.client == 0 ? 1 : 0);
	workload->done = done;
	if (count == 0) {
		finish_phase(workload);
		return;
	}
	workload->running = count;
	Node* nodes[64];
	for (uint32_t i = 0; i < count; i++)
		nodes[i] = create_node(workload, database, phase, i);
	for (uint32_t i = 0; i < count; i++)
		run_node(nodes[i]);
}

static void workload_setup(OpaqueWorkload* opaque, FDBDatabase* database, FDBPromise done) {
	start_phase(opaque, database, done, PHASE_SETUP);
}

static void workload_start(OpaqueWorkload* opaque, FDBDatabase* database, FDBPromise done) {
	start_phase(opaque, database, done, PHASE_START);
}

static void workload_check(OpaqueWorkload* opaque, FDBDatabase* database, FDBPromise done) {
	start_phase(opaque, database, done, PHASE_CHECK);
}

static void workload_get_metrics(OpaqueWorkload* opaque, FDBMetrics out) {
	Workload* workload = (Workload*)opaque;
	CALL(out, reserve, METRIC_COUNT);
	for (int i = 0; i < METRIC_COUNT; i++)
		CALL(out, push, (FDBMetric){ .key = METRIC_NAMES[i], .val = workload->metrics[i], .avg = false });
}

static double workload_get_check_timeout(OpaqueWorkload* opaque) {
	(void)opaque;
	return 3000;
}

// FoundationDB freed the workload while this node waited: the test timed out or its process died. The
// suspended Blood code sees `operation_cancelled` from this and every later call, so it unwinds and
// frees what it owns without touching FoundationDB again.
static void kill_node(Node* node) {
	node->killed = true;
	if (node->waiter) {
		node->waiter->node = NULL;
		node->waiter = NULL;
		totals.suspended--;
		totals.killed_while_suspended++;
	}
	if (node->pending) {
		fdb_future_destroy(node->pending);
		node->pending = NULL;
	}
	if (node->workload->bridge != BRIDGE_MACHINE)
		resume_blood(node);
	trace_node(node, FDBSeverity_Info, "TenaxSimKilled", node->finished ? "unwound" : "dropped");
}

static void workload_free(OpaqueWorkload* opaque) {
	Workload* workload = (Workload*)opaque;
	for (Node* node = workload->nodes; node; node = node->next)
		if (!node->finished)
			kill_node(node);
	destroy_nodes(workload);
	if (workload->done.inner)
		CALL(workload->done, free);
	if (--totals.live_workloads == 0) {
		printf("tenax_sim bridge=%s events=%lu event_hash=%016lx resumes=%lu interleaved=%lu suspended_peak=%u "
		       "traps=%u killed_while_suspended=%u\n",
		       BRIDGE_NAMES[workload->bridge],
		       totals.events,
		       totals.event_hash,
		       totals.resumes,
		       totals.interleaved_resumes,
		       totals.suspended_peak,
		       totals.traps,
		       totals.killed_while_suspended);
		totals = (struct Totals){ .event_hash = EMPTY_HASH };
	}
	free(workload);
}

static struct FDBWorkload_VT workload_methods = {
	.free = workload_free,
	.setup = workload_setup,
	.start = workload_start,
	.check = workload_check,
	.getMetrics = workload_get_metrics,
	.getCheckTimeout = workload_get_check_timeout,
};

static void read_text(FDBWorkloadContext context, const char* name, const char* fallback, char* out, size_t size) {
	FDBString text = CALL(context, getOption, name, fallback);
	snprintf(out, size, "%s", text.inner);
	CALL(text, free);
}

static uint32_t read_number(FDBWorkloadContext context, const char* name, const char* fallback) {
	char text[32];
	read_text(context, name, fallback, text, sizeof(text));
	return (uint32_t)strtoul(text, NULL, 10);
}

static uint32_t read_choice(FDBWorkloadContext context, const char* name, const char* const* choices, uint32_t count) {
	char text[32];
	read_text(context, name, choices[0], text, sizeof(text));
	for (uint32_t i = 0; i < count; i++)
		if (!strcmp(text, choices[i]))
			return i;
	fprintf(stderr, "tenax_sim: unknown %s '%s'\n", name, text);
	abort();
}

__attribute__((visibility("default"))) FDBWorkload workloadCFactory(const char* name, FDBWorkloadContext context) {
	(void)name;
	static bool selected;
	if (!selected) {
		require(fdb_select_api_version(FDB_API_VERSION), "fdb_select_api_version");
		selected = true;
	}

	Workload* workload = calloc(1, sizeof(Workload));
	workload->context = context;
	workload->bridge = read_choice(context, "bridge", BRIDGE_NAMES, 4);
	workload->config = (SimConfig){
		.client = (uint32_t)CALL(context, clientId),
		.clients = (uint32_t)CALL(context, clientCount),
		.nodes = read_number(context, "nodes", "3"),
		.accounts = read_number(context, "accounts", "10"),
		.transfers = read_number(context, "transfers", "20"),
		.tasks = read_number(context, "tasks", "0"),
		.fault = read_choice(context, "fault", FAULT_NAMES, 4),
		.fault_client = read_number(context, "faultClient", "0"),
		.fault_at = read_number(context, "faultAt", "5"),
		.print_events = read_number(context, "printEvents", "0"),
	};
	if (workload->config.nodes > 64) {
		fprintf(stderr, "tenax_sim: at most 64 nodes per client\n");
		abort();
	}
	totals.live_workloads++;
	return (FDBWorkload){
		.api_version = FDB_WORKLOAD_API_VERSION,
		.inner = (OpaqueWorkload*)workload,
		.vt = &workload_methods,
	};
}

// ---------------------------------------------------------------------------------------------
// Called by Blood, on Blood's stack. These only post a request; `start_request` serves it.
// ---------------------------------------------------------------------------------------------

static int32_t call_simulator(Request request) {
	Node* node = current;
	if (!node->killed) {
		node->request = request;
		suspend_blood(node);
	}
	if (node->killed) {
		drop_data(node);
		node->error = ERROR_OPERATION_CANCELLED;
	}
	return node->error;
}

int32_t tnx_sim_begin(uint64_t* transaction) {
	int32_t error = call_simulator((Request){ .operation = OP_BEGIN });
	*transaction = (uint64_t)(uintptr_t)current->transaction;
	return error;
}

// Sets `value_length` to `UINT64_MAX` when the key is absent; `tnx_sim_take` copies the value.
int32_t tnx_sim_get(uint64_t transaction, const uint8_t* key, size_t key_length, uint64_t* value_length) {
	int32_t error = call_simulator(
	    (Request){ .operation = OP_GET, .transaction = transaction, .key = key, .key_length = key_length });
	*value_length = current->present ? current->data_length : UINT64_MAX;
	return error;
}

void tnx_sim_take(uint8_t* out, size_t length) {
	if (length <= current->data_length)
		memcpy(out, current->data, length);
}

int32_t tnx_sim_set(uint64_t transaction,
                    const uint8_t* key,
                    size_t key_length,
                    const uint8_t* value,
                    size_t value_length) {
	return call_simulator((Request){ .operation = OP_SET,
	                                 .transaction = transaction,
	                                 .key = key,
	                                 .key_length = key_length,
	                                 .value = value,
	                                 .value_length = value_length });
}

int32_t tnx_sim_commit(uint64_t transaction) {
	return call_simulator((Request){ .operation = OP_COMMIT, .transaction = transaction });
}

void tnx_sim_rollback(uint64_t transaction) {
	(void)call_simulator((Request){ .operation = OP_ROLLBACK, .transaction = transaction });
}

void tnx_sim_sleep(double seconds) {
	(void)call_simulator((Request){ .operation = OP_SLEEP, .seconds = seconds });
}

void tnx_sim_event(const uint8_t* text, size_t length) {
	// The state machine already runs on the simulator's stack.
	if (current->workload->bridge == BRIDGE_MACHINE)
		record_event(current, text, length);
	else
		(void)call_simulator((Request){ .operation = OP_EVENT, .key = text, .key_length = length });
}

void tnx_sim_count(uint32_t metric) {
	if (metric < METRIC_COUNT)
		current->workload->metrics[metric] += 1;
}

int32_t tnx_sim_retryable(int32_t error) {
	return fdb_error_predicate(FDB_ERROR_PREDICATE_RETRYABLE, error);
}

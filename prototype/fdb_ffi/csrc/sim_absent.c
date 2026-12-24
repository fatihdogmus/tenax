// Blood links the `@export` functions of every package a program depends on, so the ones in `sim_*.blood`
// end up in the SQL node and the benchmark too. What they call exists only in sim_shim.c, which is part
// of the simulator's library alone. These weak stand-ins let the other programs link. Nothing there
// calls them, and in the simulator's library the real functions replace them.
#include <stdlib.h>

#define ABSENT(name) \
    __attribute__((weak, noreturn)) void name(void) { abort(); }

ABSENT(tnx_sim_begin)
ABSENT(tnx_sim_get)
ABSENT(tnx_sim_take)
ABSENT(tnx_sim_set)
ABSENT(tnx_sim_commit)
ABSENT(tnx_sim_rollback)
ABSENT(tnx_sim_sleep)
ABSENT(tnx_sim_event)
ABSENT(tnx_sim_count)
ABSENT(tnx_sim_retryable)

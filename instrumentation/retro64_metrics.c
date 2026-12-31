/* Retro64 diagnostic instrumentation, GPL-2.0-or-later */
#define _POSIX_C_SOURCE 200809L
#include "retro64_metrics.h"
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdatomic.h>
#include <time.h>
#include <errno.h>
#include <string.h>

struct totals {
    atomic_uint_fast64_t calls, ns, max_ns;
};
static struct totals stages[R64_STAGE_COUNT];
static atomic_uint_fast64_t events[R64_EVENT_COUNT];
static atomic_bool active;
static uint64_t total_frames, included_frames, warmup;
static const char *output;
// JIT observation is on the emulator CPU thread. Not a native basic-block
// execution counter: linked native jumps need not pass through get_addr_ht.
#define R64_HOT_SLOTS 4096U
struct r64_hot {uint32_t pc; uint64_t sampled_lookups, compilations; unsigned used;};
static struct r64_hot hot[R64_HOT_SLOTS];
static uint64_t hot_dropped, hot_seq;
void r64_jit_observe(uint32_t pc,unsigned compile) {
    if(!atomic_load_explicit(&active,memory_order_relaxed)) return;
    if(!compile && (++hot_seq & 31U)) return;
    unsigned idx=(pc^(pc>>12)^(pc>>20))*UINT32_C(2654435761);
    idx=(idx>>20)&(R64_HOT_SLOTS-1U);
    for(unsigned i=0;i<4;i++) {
        struct r64_hot *e=&hot[(idx+i)&(R64_HOT_SLOTS-1U)];
        if(!e->used){e->pc=pc;e->used=1;}
        if(e->pc==pc) {
            if(compile) ++e->compilations; else ++e->sampled_lookups;
            return;
        }
    }
    ++hot_dropped;
}
static const char *const stage_names[] = {
    "emu_slice", "jit_compile", "rsp_graphics", "rsp_audio", "rsp_other",
    "gl_display_list", "gl_rdp_list", "gl_vi", "texture_update",
    "texture_crc", "color_readback"
};
static const char *const event_names[] = {"texture_current_hit","texture_lru_hit","texture_miss"};
static uint64_t ns_now(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return 0;
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}
void r64_profile_init(void) {
    output = getenv("RETRO64_INTERNAL_PROFILE_OUT");
    if (output && (!*output || output[0]!='/')) output = NULL;
    total_frames = included_frames = warmup = 0;
    memset(hot,0,sizeof hot); hot_dropped=hot_seq=0;
    const char *w = getenv("RETRO64_INTERNAL_WARMUP");
    if (w && *w >= '0' && *w <= '9') {
        char *end;
        errno = 0;
        unsigned long long v = strtoull(w,&end,10);
        if (!errno && !*end) warmup = v;
    }
    atomic_store_explicit(&active,0,memory_order_relaxed);
    for (unsigned i=0;i<R64_STAGE_COUNT;i++) {
        atomic_store(&stages[i].calls,0);
        atomic_store(&stages[i].ns,0);
        atomic_store(&stages[i].max_ns,0);
    }
    for (unsigned i=0;i<R64_EVENT_COUNT;i++) atomic_store(&events[i],0);
}
void r64_frame_begin(void) {
    if (!output) return;
    ++total_frames;
    if (total_frames > warmup) {
        ++included_frames;
        atomic_store_explicit(&active,1,memory_order_relaxed);
    }
}
void r64_frame_end(void) {
    atomic_store_explicit(&active,0,memory_order_relaxed);
}
r64_scope r64_scope_begin(unsigned stage) {
    r64_scope s = {0,stage};
    if (stage < R64_STAGE_COUNT && atomic_load_explicit(&active,memory_order_relaxed))
        s.started = ns_now();
    return s;
}
void r64_scope_end(r64_scope *s) {
    if (!s->started || s->stage >= R64_STAGE_COUNT) return;
    uint64_t end = ns_now();
    if (end < s->started) return;
    uint64_t delta = end - s->started;
    struct totals *t = &stages[s->stage];
    atomic_fetch_add_explicit(&t->calls,1,memory_order_relaxed);
    atomic_fetch_add_explicit(&t->ns,delta,memory_order_relaxed);
    uint_fast64_t prev = atomic_load_explicit(&t->max_ns,memory_order_relaxed);
    while (delta > prev && !atomic_compare_exchange_weak_explicit(&t->max_ns,&prev,delta,
           memory_order_relaxed,memory_order_relaxed)) {}
    s->started = 0;
}
void r64_event_add(unsigned event) {
    if (event < R64_EVENT_COUNT && atomic_load_explicit(&active,memory_order_relaxed))
        atomic_fetch_add_explicit(&events[event],1,memory_order_relaxed);
}
void r64_profile_finish(void) {
    r64_frame_end();
    if (!output) return;
    FILE *f = fopen(output,"wx");
    if (!f) {
        fprintf(stderr,"Retro64 internal profile: %s\n",strerror(errno));
        output=NULL;
        return;
    }
    fprintf(f,"{\n  \"schema\":1,\n  \"warmup\":%" PRIu64 ",\n  \"total_runs\":%" PRIu64
              ",\n  \"measured_runs\":%" PRIu64 ",\n  \"stages\":{\n",warmup,total_frames,included_frames);
    for (unsigned i=0;i<R64_STAGE_COUNT;i++)
        fprintf(f,"    \"%s\":{\"calls\":%" PRIuFAST64 ",\"total_ns\":%" PRIuFAST64
                  ",\"max_ns\":%" PRIuFAST64 "}%s\n",stage_names[i],
                  atomic_load(&stages[i].calls),atomic_load(&stages[i].ns),
                  atomic_load(&stages[i].max_ns),i+1<R64_STAGE_COUNT?",":"");
    fputs("  },\n  \"events\":{\n",f);
    for (unsigned i=0;i<R64_EVENT_COUNT;i++)
        fprintf(f,"    \"%s\":%" PRIuFAST64 "%s\n",event_names[i],
                atomic_load(&events[i]),i+1<R64_EVENT_COUNT?",":"");
    fprintf(f,"  },\n  \"jit_observation\":{\"lookup_sample_stride\":32,\"dropped\":%" PRIu64 ",\"addresses\":[",hot_dropped);
    unsigned first=1;
    for(unsigned i=0;i<R64_HOT_SLOTS;i++) if(hot[i].used) {
        fprintf(f,"%s{\"pc\":%" PRIu32 ",\"sampled_lookups\":%" PRIu64 ",\"compilations\":%" PRIu64 "}",
                first?"":",",hot[i].pc,hot[i].sampled_lookups,hot[i].compilations);
        first=0;
    }
    fputs("]}\n}\n",f);
    if (fclose(f)) fprintf(stderr,"Retro64 internal profile: write failed\n");
    output = NULL;
}

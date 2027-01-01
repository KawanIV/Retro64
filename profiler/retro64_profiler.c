/*
 * Retro64 0.1.1 - transparent Libretro timing proxy (Linux x86-64).
 * Original Retro64 infrastructure. Not an N64 emulator itself.
 * The ABI declarations below describe public Libretro function signatures.
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#define _POSIX_C_SOURCE 200809L
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <stddef.h>
#include <dlfcn.h>
#include <time.h>
#include <stdatomic.h>
#include <locale.h>
#include <errno.h>
#include <string.h>

struct retro_game_info;
struct retro_system_info;
struct retro_game_geometry {
    unsigned base_width, base_height, max_width, max_height;
    float aspect_ratio;
};
struct retro_system_timing { double fps, sample_rate; };
struct retro_system_av_info {
    struct retro_game_geometry geometry;
    struct retro_system_timing timing;
};
typedef bool (*env_cb)(unsigned, void *);
typedef void (*video_cb)(const void *, unsigned, unsigned, size_t);
typedef void (*audio_cb)(int16_t, int16_t);
typedef size_t (*audio_batch_cb)(const int16_t *, size_t);
typedef void (*poll_cb)(void);
typedef int16_t (*input_cb)(unsigned, unsigned, unsigned, unsigned);

static void *core;
static FILE *trace, *state_trace;
static uint64_t state_interval;
static locale_t numeric_locale;
static uint64_t index_run, previous_start;
static double nominal_fps;
static uint64_t max_runs;
static env_cb frontend_env;
static video_cb frontend_video;
static audio_cb frontend_audio;
static audio_batch_cb frontend_batch;
static atomic_uint_fast64_t video_new, video_duplicate, audio_requested, audio_accepted;

static void fail(const char *message) {
    fprintf(stderr, "Retro64 profiler: %s\n", message);
    abort();
}
static void *symbol(const char *name) {
    if (!core) {
        const char *path = getenv("RETRO64_TARGET_CORE");
        if (!path || path[0] != '/') fail("RETRO64_TARGET_CORE requires an absolute path");
        core = dlopen(path, RTLD_NOW | RTLD_LOCAL);
        if (!core) fail(dlerror());
    }
    dlerror();
    void *p = dlsym(core, name);
    const char *error = dlerror();
    if (error || !p) fail(error ? error : name);
    return p;
}
static uint64_t now_ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) fail("clock_gettime failed");
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

/* The POSIX dlsym contract supports conversion to a function pointer. */
#define FWD_VOID(name, args, vals) \
    void name args { static void (*fn) args; if (!fn) fn = (void (*) args)symbol(#name); fn vals; }
#define FWD_RET(type, name, args, vals) \
    type name args { static type (*fn) args; if (!fn) fn = (type (*) args)symbol(#name); return fn vals; }

void retro_set_environment(env_cb cb) {
    frontend_env = cb;
    ((void (*)(env_cb))symbol("retro_set_environment"))(cb);
}
FWD_VOID(retro_set_input_poll, (poll_cb cb), (cb))
/* Neutral input makes boot/attract runs independent of physical controllers.
 * Keep normal forwarding for manual play and old workflows. */
static int16_t neutral_input(unsigned port, unsigned device, unsigned index, unsigned id) {
    (void)port; (void)device; (void)index; (void)id;
    return 0;
}
void retro_set_input_state(input_cb cb) {
    const char *mode = getenv("RETRO64_NEUTRAL_INPUT");
    ((void (*)(input_cb))symbol("retro_set_input_state"))(
        mode && strcmp(mode, "1") == 0 ? neutral_input : cb);
}
FWD_RET(unsigned, retro_api_version, (void), ())
FWD_VOID(retro_get_system_info, (struct retro_system_info *info), (info))
FWD_VOID(retro_set_controller_port_device, (unsigned port, unsigned device), (port, device))
FWD_VOID(retro_reset, (void), ())
FWD_RET(size_t, retro_serialize_size, (void), ())
FWD_RET(bool, retro_serialize, (void *data, size_t size), (data, size))
FWD_RET(bool, retro_unserialize, (const void *data, size_t size), (data, size))
FWD_VOID(retro_cheat_reset, (void), ())
FWD_VOID(retro_cheat_set, (unsigned i, bool enabled, const char *code), (i, enabled, code))
FWD_RET(bool, retro_load_game, (const struct retro_game_info *info), (info))
FWD_RET(bool, retro_load_game_special, (unsigned type, const struct retro_game_info *info, size_t count), (type, info, count))
FWD_VOID(retro_unload_game, (void), ())
FWD_RET(unsigned, retro_get_region, (void), ())
FWD_RET(void *, retro_get_memory_data, (unsigned id), (id))
FWD_RET(size_t, retro_get_memory_size, (unsigned id), (id))

static void timed_video(const void *data, unsigned w, unsigned h, size_t pitch) {
    /* Non-null includes the HW framebuffer sentinel, not unique game frames. */
    if (data) atomic_fetch_add_explicit(&video_new, 1, memory_order_relaxed);
    else atomic_fetch_add_explicit(&video_duplicate, 1, memory_order_relaxed);
    frontend_video(data, w, h, pitch);
}
static void timed_audio(int16_t l, int16_t r) {
    atomic_fetch_add_explicit(&audio_requested, 1, memory_order_relaxed);
    frontend_audio(l, r);
    atomic_fetch_add_explicit(&audio_accepted, 1, memory_order_relaxed);
}
static size_t timed_batch(const int16_t *data, size_t frames) {
    atomic_fetch_add_explicit(&audio_requested, frames, memory_order_relaxed);
    size_t accepted = frontend_batch(data, frames);
    atomic_fetch_add_explicit(&audio_accepted, accepted, memory_order_relaxed);
    return accepted;
}
void retro_set_video_refresh(video_cb cb) {
    frontend_video = cb;
    ((void (*)(video_cb))symbol("retro_set_video_refresh"))(cb ? timed_video : NULL);
}
void retro_set_audio_sample(audio_cb cb) {
    frontend_audio = cb;
    ((void (*)(audio_cb))symbol("retro_set_audio_sample"))(cb ? timed_audio : NULL);
}
void retro_set_audio_sample_batch(audio_batch_cb cb) {
    frontend_batch = cb;
    ((void (*)(audio_batch_cb))symbol("retro_set_audio_sample_batch"))(cb ? timed_batch : NULL);
}
void retro_get_system_av_info(struct retro_system_av_info *info) {
    ((void (*)(struct retro_system_av_info *))symbol("retro_get_system_av_info"))(info);
    nominal_fps = info->timing.fps;
}
void retro_init(void) {
    const char *path = getenv("RETRO64_PROFILE_OUT");
    if (!path || path[0] != '/') fail("RETRO64_PROFILE_OUT requires an absolute path");
    if (trace) fail("retro_init called twice without deinit");
    numeric_locale = newlocale(LC_NUMERIC_MASK, "C", (locale_t)0);
    if (!numeric_locale) fail("failed to initialize numeric locale");
    trace = fopen(path, "wx");
    if (!trace) fail("cannot exclusively create trace output");
    if (setvbuf(trace, NULL, _IOFBF, 65536)) fail("cannot buffer trace");
    fputs("run,start_ns,duration_ns,start_delta_ns,nominal_fps,video_nonnull,video_null,audio_requested,audio_accepted\n", trace);
    const char *limit = getenv("RETRO64_PROFILE_MAX_RUNS");
    max_runs = 0;
    if (limit) {
        char *end;
        errno = 0;
        unsigned long long value = strtoull(limit, &end, 10);
        if (errno || limit[0] < '0' || limit[0] > '9' || *end || !value || !frontend_env)
            fail("invalid profiler run limit or missing frontend callback");
        max_runs = value;
    }
    const char *state_path = getenv("RETRO64_VALIDATE_STATE_OUT");
    state_interval = 0;
    if (state_path) {
        const char *period = getenv("RETRO64_VALIDATE_STATE_INTERVAL");
        char *end = NULL;
        errno = 0;
        unsigned long long n = period ? strtoull(period, &end, 10) : 0;
        if (state_path[0] != '/' || !period || !end || *end || errno || !n || period[0]<'0' || period[0]>'9')
            fail("invalid state-validation output or interval");
        state_trace = fopen(state_path, "wx");
        if (!state_trace) fail("cannot create state validation output");
        fputs("run,bytes,fnv1a64\n", state_trace);
        state_interval = n;
    }
    index_run = previous_start = 0;
    nominal_fps = 0.0;
    ((void (*)(void))symbol("retro_init"))();
}
void retro_deinit(void) {
    ((void (*)(void))symbol("retro_deinit"))();
    if (trace) {
        if (fclose(trace)) fail("failed to flush trace");
        trace = NULL;
    }
    if (state_trace) {
        if (fclose(state_trace)) fail("failed to flush state validation trace");
        state_trace = NULL;
    }
    if (numeric_locale) { freelocale(numeric_locale); numeric_locale = (locale_t)0; }
    /* Keep core handle alive: forwarders cache its symbols. */
}
void retro_run(void) {
    static void (*fn)(void);
    if (!fn) fn = (void (*)(void))symbol("retro_run");
    atomic_store_explicit(&video_new, 0, memory_order_relaxed);
    atomic_store_explicit(&video_duplicate, 0, memory_order_relaxed);
    atomic_store_explicit(&audio_requested, 0, memory_order_relaxed);
    atomic_store_explicit(&audio_accepted, 0, memory_order_relaxed);
    uint64_t start = now_ns();
    fn();
    uint64_t elapsed = now_ns() - start;
    uint64_t delta = previous_start ? start - previous_start : 0;
    previous_start = start;
    if (!trace) fail("retro_run without retro_init");
    locale_t previous_locale = uselocale(numeric_locale);
    if (!previous_locale) fail("failed to apply numeric locale");
    int written = fprintf(trace, "%llu,%llu,%llu,%llu,%.9g,%llu,%llu,%llu,%llu\n",
        (unsigned long long)++index_run, (unsigned long long)start,
        (unsigned long long)elapsed, (unsigned long long)delta, nominal_fps,
        (unsigned long long)atomic_load_explicit(&video_new, memory_order_relaxed),
        (unsigned long long)atomic_load_explicit(&video_duplicate, memory_order_relaxed),
        (unsigned long long)atomic_load_explicit(&audio_requested, memory_order_relaxed),
        (unsigned long long)atomic_load_explicit(&audio_accepted, memory_order_relaxed));
    if (!uselocale(previous_locale)) fail("failed to restore numeric locale");
    if (written < 0) fail("failed to write trace");
    if (state_trace && (index_run % state_interval == 0 || (max_runs && index_run == max_runs))) {
        // RETRO_MEMORY_SYSTEM_RAM=2. Never serialize, modify, or export game data.
        const unsigned char *ram = retro_get_memory_data(2);
        size_t bytes = retro_get_memory_size(2);
        uint64_t hash = UINT64_C(14695981039346656037);
        if (ram && bytes && bytes <= 64u*1024u*1024u) {
            for (size_t i=0;i<bytes;i++) hash=(hash^ram[i])*UINT64_C(1099511628211);
            if (fprintf(state_trace,"%llu,%zu,%016llx\n",(unsigned long long)index_run,bytes,(unsigned long long)hash)<0)
                fail("state-validation write failed");
        } else if (fprintf(state_trace,"%llu,0,unavailable\n",(unsigned long long)index_run)<0)
            fail("state-validation write failed");
        if (fflush(state_trace)) fail("state-validation flush failed");
    }
    if (max_runs && index_run >= max_runs) {
        /* Publish completion only after every requested row is visible. Flush
         * any overrun too, so the runner can reject an ignored shutdown. */
        if (fflush(trace)) fail("failed to flush completed trace");
        if (index_run == max_runs) {
            const char *done = getenv("RETRO64_PROFILE_DONE");
            if (done) {
                if (done[0] != '/') fail("completion path must be absolute");
                FILE *marker = fopen(done, "wx");
                if (!marker) fail("failed to create completion marker");
                if (fprintf(marker, "%llu\n", (unsigned long long)index_run) < 0 ||
                    fclose(marker)) fail("failed to write completion marker");
            }
            frontend_env(7 /* RETRO_ENVIRONMENT_SHUTDOWN */, NULL);
        }
    }
}

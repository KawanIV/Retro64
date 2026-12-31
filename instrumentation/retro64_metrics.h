/* Retro64 diagnostic instrumentation, GPL-2.0-or-later */
#ifndef RETRO64_METRICS_H
#define RETRO64_METRICS_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
enum r64_stage {
    R64_EMU_SLICE, R64_JIT_COMPILE, R64_RSP_GFX, R64_RSP_AUDIO,
    R64_RSP_OTHER, R64_GL_DISPLAY_LIST, R64_GL_RDP_LIST, R64_GL_VI,
    R64_TEXTURE_UPDATE, R64_TEXTURE_CRC, R64_COLOR_READBACK, R64_STAGE_COUNT
};
enum r64_event {
    R64_TEXTURE_CURRENT_HIT, R64_TEXTURE_LRU_HIT, R64_TEXTURE_MISS, R64_EVENT_COUNT
};
typedef struct { uint64_t started; unsigned stage; } r64_scope;
void r64_profile_init(void);
void r64_profile_finish(void);
void r64_frame_begin(void);
void r64_frame_end(void);
r64_scope r64_scope_begin(unsigned stage);
void r64_scope_end(r64_scope *scope);
void r64_event_add(unsigned event);
void r64_jit_observe(uint32_t pc, unsigned compile);
#ifdef __cplusplus
}
#endif
/* GCC and Clang cleanup handles all normal return paths in C and C++. */
#define R64_SCOPE(stage) r64_scope r64_scope_local __attribute__((cleanup(r64_scope_end))) = r64_scope_begin(stage)
#define R64_MEASURE(stage, code) do { R64_SCOPE(stage); code; } while (0)
#endif

/*
 * PCM helpers between the MP3 decoder and the I2S DMA buffers.
 *
 * MAX98357A LRCLK only supports 8, 16, 32, 44.1, 48, 88.2 and 96 kHz.
 * MP3 can also be 11.025, 12, 22.05 or 24 kHz; those are upsampled by an
 * integer factor (x2 / x4, linear interpolation) to 44.1 or 48 kHz.
 * Anything else is rejected and reported as a decode error.
 */
#ifndef SB_AUDIO_H
#define SB_AUDIO_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define SB_UPSAMPLE_MAX 4u

typedef struct {
    uint32_t out_rate;
    uint8_t factor; /* 1, 2 or 4 */
} sb_rate_plan_t;

/* Returns false if `in_rate` cannot be played. */
bool sb_rate_plan(uint32_t in_rate, sb_rate_plan_t *plan);

typedef struct {
    int16_t prev;
    bool primed;
    uint8_t factor;
} sb_upsampler_t;

void sb_upsampler_init(sb_upsampler_t *u, uint8_t factor);

/* Writes n * factor samples to `out` (must not alias `in`). Returns count. */
size_t sb_upsample(sb_upsampler_t *u, const int16_t *in, size_t n, int16_t *out);

/* Average interleaved channels into mono. `out` may alias `in`. Returns frames. */
size_t sb_pcm_downmix(const int16_t *in, size_t frames, uint8_t channels, int16_t *out);

/* Scale mono by a Q15 gain and write the same sample to both I2S slots
 * (out holds 2 * n samples). */
void sb_pcm_gain_to_stereo(const int16_t *mono, size_t n, uint16_t gain_q15, int16_t *out);

/*
 * Bounded-retry guard for corrupt or unsupported streams: abort a file after
 * too many consecutive decoder errors, or after too many input bytes with no
 * PCM produced (covers garbage that the parser silently skips).
 */
#define SB_DECODE_MAX_CONSECUTIVE_ERRORS 16u
#define SB_DECODE_MAX_BYTES_WITHOUT_OUTPUT (512u * 1024u) /* allows large ID3 art */

typedef struct {
    uint32_t consecutive_errors;
    uint32_t bytes_without_output;
    uint32_t total_errors;
    uint64_t total_output_bytes;
} sb_decode_guard_t;

typedef enum {
    SB_DECODE_CONTINUE = 0,
    SB_DECODE_ABORT,
} sb_decode_verdict_t;

void sb_decode_guard_init(sb_decode_guard_t *g);
sb_decode_verdict_t sb_decode_guard_step(sb_decode_guard_t *g, bool error, uint32_t consumed_bytes,
                                         uint32_t output_bytes);
/* At end of file: true if the file never produced audio (report as error). */
bool sb_decode_guard_produced_nothing(const sb_decode_guard_t *g);

#ifdef __cplusplus
}
#endif

#endif

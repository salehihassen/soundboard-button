#include "sb_audio.h"

bool sb_rate_plan(uint32_t in_rate, sb_rate_plan_t *plan)
{
    switch (in_rate) {
    case 8000:
    case 16000:
    case 32000:
    case 44100:
    case 48000:
    case 88200:
    case 96000:
        plan->out_rate = in_rate;
        plan->factor = 1;
        return true;
    case 22050:
    case 24000:
        plan->out_rate = in_rate * 2;
        plan->factor = 2;
        return true;
    case 11025:
    case 12000:
        plan->out_rate = in_rate * 4;
        plan->factor = 4;
        return true;
    default:
        return false;
    }
}

void sb_upsampler_init(sb_upsampler_t *u, uint8_t factor)
{
    u->prev = 0;
    u->primed = false;
    u->factor = (factor == 0 || factor > SB_UPSAMPLE_MAX) ? 1 : factor;
}

size_t sb_upsample(sb_upsampler_t *u, const int16_t *in, size_t n, int16_t *out)
{
    size_t i;
    size_t o = 0;
    int32_t f = u->factor;

    for (i = 0; i < n; i++) {
        int32_t x = in[i];
        int32_t k;
        if (!u->primed) {
            u->prev = (int16_t)x;
            u->primed = true;
        }
        /* Interpolate from the previous input to this one; the last output
         * of each group equals the input sample exactly. */
        for (k = 1; k <= f; k++) {
            out[o++] = (int16_t)(u->prev + ((x - u->prev) * k) / f);
        }
        u->prev = (int16_t)x;
    }
    return o;
}

size_t sb_pcm_downmix(const int16_t *in, size_t frames, uint8_t channels, int16_t *out)
{
    size_t i;
    if (channels <= 1) {
        if (out != in) {
            for (i = 0; i < frames; i++) {
                out[i] = in[i];
            }
        }
        return frames;
    }
    for (i = 0; i < frames; i++) {
        int32_t sum = 0;
        uint8_t c;
        for (c = 0; c < channels; c++) {
            sum += in[i * channels + c];
        }
        out[i] = (int16_t)(sum / channels);
    }
    return frames;
}

void sb_pcm_gain_to_stereo(const int16_t *mono, size_t n, uint16_t gain_q15, int16_t *out)
{
    size_t i;
    /* Walk backwards so `out` may share storage with `mono` (out = 2x size). */
    for (i = n; i-- > 0;) {
        int32_t s = ((int32_t)mono[i] * (int32_t)gain_q15) >> 15;
        if (s > INT16_MAX) {
            s = INT16_MAX;
        } else if (s < INT16_MIN) {
            s = INT16_MIN;
        }
        out[2 * i] = (int16_t)s;
        out[2 * i + 1] = (int16_t)s;
    }
}

void sb_decode_guard_init(sb_decode_guard_t *g)
{
    g->consecutive_errors = 0;
    g->bytes_without_output = 0;
    g->total_errors = 0;
    g->total_output_bytes = 0;
}

sb_decode_verdict_t sb_decode_guard_step(sb_decode_guard_t *g, bool error, uint32_t consumed_bytes,
                                         uint32_t output_bytes)
{
    if (error) {
        g->consecutive_errors++;
        g->total_errors++;
    } else {
        g->consecutive_errors = 0;
    }
    if (output_bytes > 0) {
        g->bytes_without_output = 0;
        g->total_output_bytes += output_bytes;
    } else {
        g->bytes_without_output += consumed_bytes;
    }
    if (g->consecutive_errors >= SB_DECODE_MAX_CONSECUTIVE_ERRORS ||
        g->bytes_without_output >= SB_DECODE_MAX_BYTES_WITHOUT_OUTPUT) {
        return SB_DECODE_ABORT;
    }
    return SB_DECODE_CONTINUE;
}

bool sb_decode_guard_produced_nothing(const sb_decode_guard_t *g)
{
    return g->total_output_bytes == 0;
}

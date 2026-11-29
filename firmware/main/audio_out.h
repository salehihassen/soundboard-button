/*
 * I2S output to the MAX98357A: 16-bit Philips stereo frames, the same mono
 * sample in both slots, no MCLK. The channel runs continuously and sends
 * zeros when idle (auto-clear), so BCLK and LRCLK always start/stop together.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

esp_err_t audio_out_init(void);

/* Prepare to play at `rate_hz` (reconfigures clocks while muted), then unmute. */
esp_err_t audio_out_begin(uint32_t rate_hz);

/* Write interleaved stereo frames; blocks until queued (bounded timeout). */
esp_err_t audio_out_write(const int16_t *stereo, size_t frames);

/* Finish a sound. drain=true (played to the end): push silence through the
 * DMA ring so the queued tail plays out, then mute. drain=false (cancelled or
 * failed): mute at once and overwrite the ring with silence without waiting,
 * so the next sound starts quickly and no stale audio remains. */
void audio_out_end(bool drain);

uint32_t audio_out_rate(void);

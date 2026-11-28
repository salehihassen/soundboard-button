/*
 * I2S output to the MAX98357A: 16-bit Philips stereo frames, the same mono
 * sample in both slots, no MCLK. The channel runs continuously and sends
 * zeros when idle (auto-clear), so BCLK and LRCLK always start/stop together.
 */
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

esp_err_t audio_out_init(void);

/* Prepare to play at `rate_hz` (reconfigures clocks while muted), then unmute. */
esp_err_t audio_out_begin(uint32_t rate_hz);

/* Write interleaved stereo frames; blocks until queued (bounded timeout). */
esp_err_t audio_out_write(const int16_t *stereo, size_t frames);

/* Mute the amplifier, then push silence through the DMA ring so no stale
 * audio remains for the next start. */
void audio_out_end(void);

uint32_t audio_out_rate(void);

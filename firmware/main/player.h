/*
 * Player task: owns the card (mount/scan/unmount), the decoder and I2S.
 * Requests arrive through a single latest-wins slot; a new request cancels
 * the current file between decode chunks.
 */
#pragma once

#include "esp_err.h"
#include "sb_controller.h"

esp_err_t player_start(void);

/* Safe to call from any task. Overwrites any request not yet taken. */
void player_post(sb_request_t req);

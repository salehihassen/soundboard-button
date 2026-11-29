/* Board-level GPIO: button, LED, card detect and amplifier sequencing. */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"

esp_err_t board_init(void);

/* Monotonic milliseconds since boot (wraps after ~49 days; users subtract). */
uint32_t board_now_ms(void);

bool board_button_pressed(void);
void board_led_set(bool on);

/* True when the detect switch reports a card. Always true with detect disabled. */
bool board_card_present(void);
bool board_card_detect_enabled(void);

/*
 * MAX98357A sequencing. SD_MODE must never be above the amp's VDD, so:
 *   power on:  AMP_PWR_EN high, wait >= 20 ms, then AMP_SD high (unmute);
 *   power off: AMP_SD low first, then AMP_PWR_EN low.
 * AMP_SD low = amplifier shutdown, used as the idle mute.
 */
void board_amp_power(bool on);
void board_amp_unmute(void);
void board_amp_mute(void);

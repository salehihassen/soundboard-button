/* Arcade button lamp: LEDC PWM on BTN_LED (GPIO16) rendering sb_lamp levels.
 * lamp_render() is called from the LED task every 10 ms. */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"

esp_err_t lamp_init(void);
void lamp_set_playing(bool playing);
void lamp_pulse(uint32_t hold_ms);
void lamp_render(uint32_t now_ms);

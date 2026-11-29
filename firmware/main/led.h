/* LED task: renders sb_led patterns (see sb_core/include/sb_led.h) and the
 * button lamp (lamp.h). */
#pragma once

#include "esp_err.h"
#include "sb_led.h"

esp_err_t led_start(void);
void led_set_base(sb_led_pattern_id_t base);
void led_flash(sb_led_pattern_id_t code);

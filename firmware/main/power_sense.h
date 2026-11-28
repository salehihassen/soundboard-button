/* USB-C CC1/CC2 voltage sensing -> volume cap (policy in sb_core/sb_power). */
#pragma once

#include <stdint.h>

#include "esp_err.h"
#include "sb_power.h"

esp_err_t power_sense_init(void);

/* Measure (or use the fixed Kconfig class) and return the source class. */
sb_usb_source_t power_sense_read(uint32_t *cc1_mv, uint32_t *cc2_mv);

/* Effective Q15 output gain: policy cap scaled by CONFIG_SB_VOLUME_PERCENT. */
uint16_t power_sense_gain_q15(void);

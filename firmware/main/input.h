/* Button task: polls BUTTON every 1 ms, independent of card I/O and decoding. */
#pragma once

#include "esp_err.h"

esp_err_t input_start(void);

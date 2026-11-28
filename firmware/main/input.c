#include "input.h"

#include "board.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "player.h"
#include "sb_gesture.h"

static const char *TAG = "input";

static void input_task(void *arg)
{
    (void)arg;
    sb_gesture_state_t g;
    sb_gesture_init(&g, board_button_pressed(), board_now_ms());
    if (!g.armed) {
        ESP_LOGW(TAG, "button held at boot; ignored until released");
    }

    TickType_t wake = xTaskGetTickCount();
    for (;;) {
        /* CONFIG_FREERTOS_HZ=1000, so one tick is 1 ms. */
        vTaskDelayUntil(&wake, 1);
        sb_gesture_t e = sb_gesture_update(&g, board_button_pressed(), board_now_ms());
        if (e != SB_GESTURE_NONE) {
            /* No logging here: a stalled console must not delay sampling. */
            player_post(sb_request_from_gesture(e));
        }
    }
}

esp_err_t input_start(void)
{
    /* Highest application priority on core 0; the player/decoder runs on
     * core 1, so button sampling never waits for card or decode work. */
    BaseType_t ok = xTaskCreatePinnedToCore(input_task, "input", 3072, NULL, configMAX_PRIORITIES - 2, NULL, 0);
    return ok == pdPASS ? ESP_OK : ESP_ERR_NO_MEM;
}

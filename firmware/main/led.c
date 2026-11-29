#include "led.h"

#include "board.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lamp.h"

#define LED_PERIOD_MS 10

static sb_led_state_t s_state;
static portMUX_TYPE s_lock = portMUX_INITIALIZER_UNLOCKED;

static void led_task(void *arg)
{
    (void)arg;
    TickType_t wake = xTaskGetTickCount();
    for (;;) {
        portENTER_CRITICAL(&s_lock);
        uint32_t now = board_now_ms();
        bool on = sb_led_state_level(&s_state, now);
        portEXIT_CRITICAL(&s_lock);
        board_led_set(on);
        lamp_render(now);
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(LED_PERIOD_MS));
    }
}

esp_err_t led_start(void)
{
    sb_led_state_init(&s_state, SB_LED_BOOT, board_now_ms());
    BaseType_t ok = xTaskCreatePinnedToCore(led_task, "led", 2048, NULL, 2, NULL, 0);
    return ok == pdPASS ? ESP_OK : ESP_ERR_NO_MEM;
}

void led_set_base(sb_led_pattern_id_t base)
{
    uint32_t now = board_now_ms();
    portENTER_CRITICAL(&s_lock);
    sb_led_set_base(&s_state, base, now);
    portEXIT_CRITICAL(&s_lock);
}

void led_flash(sb_led_pattern_id_t code)
{
    uint32_t now = board_now_ms();
    portENTER_CRITICAL(&s_lock);
    sb_led_flash(&s_state, code, now);
    portEXIT_CRITICAL(&s_lock);
}

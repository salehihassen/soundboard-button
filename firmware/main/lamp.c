#include "lamp.h"

#include "board.h"
#include "driver/ledc.h"
#include "esp_check.h"
#include "freertos/FreeRTOS.h"
#include "sb_lamp.h"
#include "sdkconfig.h"

#include "pinmap.h"

#define LAMP_TIMER LEDC_TIMER_0
#define LAMP_CHANNEL LEDC_CHANNEL_0
#define LAMP_MODE LEDC_LOW_SPEED_MODE
#define LAMP_RES LEDC_TIMER_10_BIT
#define LAMP_DUTY_MAX (1u << 10) /* LEDC accepts 2^bits = constant high */

static const char *TAG = "lamp";

static sb_lamp_t s_lamp;
static bool s_ready;
static uint32_t s_last_duty = UINT32_MAX;
static portMUX_TYPE s_lock = portMUX_INITIALIZER_UNLOCKED;

esp_err_t lamp_init(void)
{
#if CONFIG_SB_LAMP_ENABLE
    const sb_lamp_cfg_t cfg = {
        .max_permille = CONFIG_SB_LAMP_MAX_PERCENT * 10,
        .idle_permille = CONFIG_SB_LAMP_IDLE_PERCENT * 10,
        .fade_in_ms = CONFIG_SB_LAMP_FADE_IN_MS,
        .fade_out_ms = CONFIG_SB_LAMP_FADE_OUT_MS,
    };
    sb_lamp_init(&s_lamp, &cfg, board_now_ms());

    const ledc_timer_config_t timer = {
        .speed_mode = LAMP_MODE,
        .duty_resolution = LAMP_RES,
        .timer_num = LAMP_TIMER,
        .freq_hz = CONFIG_SB_LAMP_PWM_HZ,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ESP_RETURN_ON_ERROR(ledc_timer_config(&timer), TAG, "timer");
    /* Starts at duty 0: the 100k gate pull-down already holds Q1 off. */
    const ledc_channel_config_t ch = {
        .gpio_num = SB_PIN_BTN_LED,
        .speed_mode = LAMP_MODE,
        .channel = LAMP_CHANNEL,
        .timer_sel = LAMP_TIMER,
        .duty = 0,
        .flags.output_invert = SB_PIN_BTN_LED_ACTIVE_LOW,
    };
    ESP_RETURN_ON_ERROR(ledc_channel_config(&ch), TAG, "channel");
    s_ready = true;
#endif
    return ESP_OK;
}

void lamp_set_playing(bool playing)
{
    uint32_t now = board_now_ms();
    portENTER_CRITICAL(&s_lock);
    sb_lamp_set_playing(&s_lamp, playing, now);
    portEXIT_CRITICAL(&s_lock);
}

void lamp_pulse(uint32_t hold_ms)
{
    uint32_t now = board_now_ms();
    portENTER_CRITICAL(&s_lock);
    sb_lamp_pulse(&s_lamp, hold_ms, now);
    portEXIT_CRITICAL(&s_lock);
}

void lamp_render(uint32_t now_ms)
{
    if (!s_ready) {
        return;
    }
    portENTER_CRITICAL(&s_lock);
    uint16_t level = sb_lamp_level(&s_lamp, now_ms);
    portEXIT_CRITICAL(&s_lock);
    uint32_t duty = sb_lamp_duty(level, LAMP_DUTY_MAX);
    if (duty != s_last_duty) {
        ledc_set_duty(LAMP_MODE, LAMP_CHANNEL, duty);
        ledc_update_duty(LAMP_MODE, LAMP_CHANNEL);
        s_last_duty = duty;
    }
}

#include "board.h"

#include "driver/gpio.h"
#include "esp_check.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "sdkconfig.h"

#include "pinmap.h"

#define AMP_SD_MODE_SETTLE_MS 20 /* TPS22917 t_ON ~4 ms typ with CT = 1 nF; 5x margin */

#ifdef CONFIG_SB_CARD_DETECT_NONE
#define DET_ENABLED 0
#else
#define DET_ENABLED 1
#endif
#ifdef CONFIG_SB_CARD_DETECT_ACTIVE_LOW
#define DET_ACTIVE_LOW 1
#else
#define DET_ACTIVE_LOW 0
#endif
#ifdef CONFIG_SB_CARD_DETECT_INTERNAL_PULL
#define DET_INTERNAL_PULL 1
#else
#define DET_INTERNAL_PULL 0
#endif

static const char *TAG = "board";

static bool s_amp_powered;
static uint32_t s_amp_powered_at_ms;
static bool s_amp_unmuted;

static int level_for(bool active, bool active_low)
{
    return (active != active_low) ? 1 : 0;
}

esp_err_t board_init(void)
{
    /* Amplifier off and muted first; external pulldowns already hold these
     * low through reset, so driving them low causes no transition. */
    const gpio_config_t amp = {
        .pin_bit_mask = (1ULL << SB_PIN_AMP_SD) | (1ULL << SB_PIN_AMP_PWR_EN),
        .mode = GPIO_MODE_OUTPUT,
    };
    gpio_set_level(SB_PIN_AMP_SD, 0);
    gpio_set_level(SB_PIN_AMP_PWR_EN, level_for(false, SB_PIN_AMP_PWR_EN_ACTIVE_LOW));
    ESP_RETURN_ON_ERROR(gpio_config(&amp), TAG, "gpio amp");

    const gpio_config_t led = {
        .pin_bit_mask = 1ULL << SB_PIN_LED,
        .mode = GPIO_MODE_OUTPUT,
    };
    ESP_RETURN_ON_ERROR(gpio_config(&led), TAG, "gpio led");
    board_led_set(false);

    /* External 10k pull-up on the board; internal pull-up as a backup for
     * breadboard wiring. */
    const gpio_config_t btn = {
        .pin_bit_mask = 1ULL << SB_PIN_BUTTON,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = SB_PIN_BUTTON_ACTIVE_LOW ? GPIO_PULLUP_ENABLE : GPIO_PULLUP_DISABLE,
        .pull_down_en = SB_PIN_BUTTON_ACTIVE_LOW ? GPIO_PULLDOWN_DISABLE : GPIO_PULLDOWN_ENABLE,
    };
    ESP_RETURN_ON_ERROR(gpio_config(&btn), TAG, "gpio btn");

#if DET_ENABLED
    const gpio_config_t det = {
        .pin_bit_mask = 1ULL << SB_PIN_SD_DET,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = (DET_INTERNAL_PULL && DET_ACTIVE_LOW) ? GPIO_PULLUP_ENABLE : GPIO_PULLUP_DISABLE,
        .pull_down_en = (DET_INTERNAL_PULL && !DET_ACTIVE_LOW) ? GPIO_PULLDOWN_ENABLE : GPIO_PULLDOWN_DISABLE,
    };
    ESP_RETURN_ON_ERROR(gpio_config(&det), TAG, "gpio det");
#endif
    ESP_LOGI(TAG, "pinmap for %s", SB_PINMAP_MODULE);
    return ESP_OK;
}

uint32_t board_now_ms(void)
{
    return (uint32_t)(esp_timer_get_time() / 1000);
}

bool board_button_pressed(void)
{
    return gpio_get_level(SB_PIN_BUTTON) == level_for(true, SB_PIN_BUTTON_ACTIVE_LOW);
}

void board_led_set(bool on)
{
    gpio_set_level(SB_PIN_LED, level_for(on, SB_PIN_LED_ACTIVE_LOW));
}

bool board_card_detect_enabled(void)
{
    return DET_ENABLED;
}

bool board_card_present(void)
{
#if DET_ENABLED
    return gpio_get_level(SB_PIN_SD_DET) == level_for(true, DET_ACTIVE_LOW);
#else
    return true;
#endif
}

void board_amp_power(bool on)
{
    if (on && !s_amp_powered) {
        gpio_set_level(SB_PIN_AMP_SD, 0);
        gpio_set_level(SB_PIN_AMP_PWR_EN, level_for(true, SB_PIN_AMP_PWR_EN_ACTIVE_LOW));
        s_amp_powered = true;
        s_amp_powered_at_ms = board_now_ms();
        ESP_LOGI(TAG, "amp rail on");
    } else if (!on && s_amp_powered) {
        board_amp_mute();
        gpio_set_level(SB_PIN_AMP_PWR_EN, level_for(false, SB_PIN_AMP_PWR_EN_ACTIVE_LOW));
        s_amp_powered = false;
        ESP_LOGI(TAG, "amp rail off");
    }
}

void board_amp_unmute(void)
{
    if (!s_amp_powered || s_amp_unmuted) {
        return;
    }
    uint32_t since = board_now_ms() - s_amp_powered_at_ms;
    if (since < AMP_SD_MODE_SETTLE_MS) {
        vTaskDelay(pdMS_TO_TICKS(AMP_SD_MODE_SETTLE_MS - since) + 1);
    }
    gpio_set_level(SB_PIN_AMP_SD, 1);
    s_amp_unmuted = true;
}

void board_amp_mute(void)
{
    gpio_set_level(SB_PIN_AMP_SD, 0);
    s_amp_unmuted = false;
}

/*
 * Soundboard button firmware entry point.
 *
 *   input task (core 0, 1 ms)  --gesture-->  latest-wins slot  -->  player task (core 1)
 *                                                                  | card mount/scan/unmount
 *                                                                  | fread -> esp_audio_codec MP3
 *                                                                  | downmix/upsample/gain -> I2S
 *   led task (10 ms) renders the pattern chosen by the player, and the
 *   arcade button lamp (on while playing).
 *
 * No Wi-Fi/BT/802.15.4 is initialised; the radio components are not linked.
 */
#include "audio_out.h"
#include "board.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "input.h"
#include "lamp.h"
#include "led.h"
#include "player.h"
#include "power_sense.h"
#include "sdkconfig.h"
#include "storage.h"

static const char *TAG = "main";

static void check(esp_err_t err, const char *what)
{
    /* Report and keep running: aborting here would become a reboot loop. */
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "%s failed: %s", what, esp_err_to_name(err));
        led_flash(SB_LED_CARD_ERROR);
    }
}

void app_main(void)
{
    ESP_ERROR_CHECK(board_init()); /* amp held off + muted from here on */
    check(lamp_init(), "lamp");
    check(led_start(), "led");
    check(audio_out_init(), "i2s");    /* clocks run with zeros while muted */
    check(power_sense_init(), "cc sense");
    check(storage_init(), "storage");
    check(input_start(), "input");     /* gestures are captured from now on */

    /* Let the 5 V rail and USB negotiation settle before powering the amp;
     * the amp stays in shutdown (SD_MODE low) until a sound starts. */
    vTaskDelay(pdMS_TO_TICKS(CONFIG_SB_AMP_POWER_DELAY_MS));
    board_amp_power(true);

    check(player_start(), "player");
    ESP_LOGI(TAG, "started");
}

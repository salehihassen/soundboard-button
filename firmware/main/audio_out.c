#include "audio_out.h"

#include <string.h>

#include "board.h"
#include "driver/i2s_std.h"
#include "esp_check.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"

#include "pinmap.h"

#define DMA_DESC_NUM 6
#define DMA_FRAME_NUM 240 /* 6 x 240 frames = 30 ms ring at 48 kHz */
#define WRITE_TIMEOUT_MS 200
#define DEFAULT_RATE 44100

static const char *TAG = "audio";

static i2s_chan_handle_t s_tx;
static uint32_t s_rate;
static int16_t s_zeros[DMA_FRAME_NUM * 2];

esp_err_t audio_out_init(void)
{
    i2s_chan_config_t chan_cfg = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    chan_cfg.dma_desc_num = DMA_DESC_NUM;
    chan_cfg.dma_frame_num = DMA_FRAME_NUM;
    chan_cfg.auto_clear = true; /* underrun sends zeros, never stale samples */
    ESP_RETURN_ON_ERROR(i2s_new_channel(&chan_cfg, &s_tx, NULL), TAG, "new channel");

    i2s_std_config_t std_cfg = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(DEFAULT_RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED,
            .bclk = SB_PIN_I2S_BCLK,
            .ws = SB_PIN_I2S_LRCLK,
            .dout = SB_PIN_I2S_DOUT,
            .din = I2S_GPIO_UNUSED,
        },
    };
    ESP_RETURN_ON_ERROR(i2s_channel_init_std_mode(s_tx, &std_cfg), TAG, "std mode");
    ESP_RETURN_ON_ERROR(i2s_channel_enable(s_tx), TAG, "enable");
    s_rate = DEFAULT_RATE;
    return ESP_OK;
}

uint32_t audio_out_rate(void)
{
    return s_rate;
}

static esp_err_t set_rate(uint32_t rate_hz)
{
    if (rate_hz == s_rate) {
        return ESP_OK;
    }
    /* Disabling the channel stops BCLK and LRCLK together (the amp must not
     * see LRCLK stop while BCLK runs). The amp is muted at this point. */
    ESP_RETURN_ON_ERROR(i2s_channel_disable(s_tx), TAG, "disable");
    i2s_std_clk_config_t clk = I2S_STD_CLK_DEFAULT_CONFIG(rate_hz);
    esp_err_t err = i2s_channel_reconfig_std_clock(s_tx, &clk);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "reconfig %lu Hz: %s", (unsigned long)rate_hz, esp_err_to_name(err));
        rate_hz = s_rate;
        i2s_std_clk_config_t old = I2S_STD_CLK_DEFAULT_CONFIG(rate_hz);
        i2s_channel_reconfig_std_clock(s_tx, &old);
    }
    ESP_RETURN_ON_ERROR(i2s_channel_enable(s_tx), TAG, "enable");
    if (err == ESP_OK) {
        s_rate = rate_hz;
        ESP_LOGI(TAG, "sample rate %lu Hz", (unsigned long)rate_hz);
    }
    return err;
}

esp_err_t audio_out_begin(uint32_t rate_hz)
{
    ESP_RETURN_ON_ERROR(set_rate(rate_hz), TAG, "rate");
    board_amp_unmute();
    return ESP_OK;
}

esp_err_t audio_out_write(const int16_t *stereo, size_t frames)
{
    size_t written = 0;
    return i2s_channel_write(s_tx, stereo, frames * 2 * sizeof(int16_t), &written,
                             pdMS_TO_TICKS(WRITE_TIMEOUT_MS));
}

void audio_out_end(bool drain)
{
    if (drain) {
        /* Once a full ring of zeros is queued, the real audio has played. */
        for (int i = 0; i < DMA_DESC_NUM; i++) {
            size_t written;
            if (i2s_channel_write(s_tx, s_zeros, sizeof(s_zeros), &written, pdMS_TO_TICKS(WRITE_TIMEOUT_MS)) != ESP_OK) {
                break;
            }
        }
        board_amp_mute();
        return;
    }
    board_amp_mute();
    /* Stop the channel (BCLK and LRCLK together, amp already muted), preload
     * zeros into every DMA buffer, and restart: < 1 ms instead of one ring. */
    if (i2s_channel_disable(s_tx) != ESP_OK) {
        return;
    }
    size_t loaded;
    do {
        loaded = 0;
        if (i2s_channel_preload_data(s_tx, s_zeros, sizeof(s_zeros), &loaded) != ESP_OK) {
            break;
        }
    } while (loaded == sizeof(s_zeros));
    i2s_channel_enable(s_tx);
}

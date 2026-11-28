#include "power_sense.h"

#include <stdbool.h>

#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_check.h"
#include "esp_log.h"
#include "sdkconfig.h"

#include "pinmap.h"

#define SAMPLES 8

static const char *TAG = "power";

#ifdef CONFIG_SB_POWER_POLICY_CC_SENSE
static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cali;
static adc_channel_t s_ch[2];
static bool s_ready;
#endif
static sb_usb_source_t s_last = (sb_usb_source_t)-1;

esp_err_t power_sense_init(void)
{
#ifdef CONFIG_SB_POWER_POLICY_CC_SENSE
    static const int pins[2] = {SB_PIN_CC1_SENSE, SB_PIN_CC2_SENSE};
    adc_unit_t unit = ADC_UNIT_1;

    for (int i = 0; i < 2; i++) {
        adc_unit_t u;
        ESP_RETURN_ON_ERROR(adc_oneshot_io_to_channel(pins[i], &u, &s_ch[i]), TAG, "GPIO%d not ADC", pins[i]);
        ESP_RETURN_ON_FALSE(i == 0 || u == unit, ESP_ERR_INVALID_ARG, TAG, "CC pins on different ADC units");
        unit = u;
    }
    const adc_oneshot_unit_init_cfg_t unit_cfg = {.unit_id = unit};
    ESP_RETURN_ON_ERROR(adc_oneshot_new_unit(&unit_cfg, &s_adc), TAG, "adc unit");
    const adc_oneshot_chan_cfg_t ch_cfg = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT};
    for (int i = 0; i < 2; i++) {
        ESP_RETURN_ON_ERROR(adc_oneshot_config_channel(s_adc, s_ch[i], &ch_cfg), TAG, "adc ch");
    }
    const adc_cali_curve_fitting_config_t cali_cfg = {
        .unit_id = unit,
        .chan = s_ch[0],
        .atten = ADC_ATTEN_DB_12,
        .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    if (adc_cali_create_scheme_curve_fitting(&cali_cfg, &s_cali) != ESP_OK) {
        /* Without eFuse calibration readings are less accurate; the class
         * boundaries are wide enough that this is still usable. */
        ESP_LOGW(TAG, "no ADC calibration; using raw scaling");
        s_cali = NULL;
    }
    s_ready = true;
#endif
    return ESP_OK;
}

#ifdef CONFIG_SB_POWER_POLICY_CC_SENSE
static uint32_t read_mv(adc_channel_t ch)
{
    int sum = 0;
    for (int i = 0; i < SAMPLES; i++) {
        int raw = 0;
        int mv = 0;
        if (adc_oneshot_read(s_adc, ch, &raw) != ESP_OK) {
            continue;
        }
        if (s_cali == NULL || adc_cali_raw_to_voltage(s_cali, raw, &mv) != ESP_OK) {
            mv = raw * 3100 / 4095; /* nominal full scale at 12 dB */
        }
        sum += mv;
    }
    return (uint32_t)(sum / SAMPLES);
}
#endif

sb_usb_source_t power_sense_read(uint32_t *cc1_mv, uint32_t *cc2_mv)
{
    uint32_t cc1 = 0;
    uint32_t cc2 = 0;
    sb_usb_source_t src;
#if defined(CONFIG_SB_POWER_POLICY_CC_SENSE)
    if (s_ready) {
        cc1 = read_mv(s_ch[0]);
        cc2 = read_mv(s_ch[1]);
    }
    src = sb_power_classify(cc1, cc2);
#elif defined(CONFIG_SB_POWER_POLICY_FIXED_3A0)
    src = SB_USB_SOURCE_3A0;
#elif defined(CONFIG_SB_POWER_POLICY_FIXED_1A5)
    src = SB_USB_SOURCE_1A5;
#else
    src = SB_USB_SOURCE_DEFAULT;
#endif
    if (src != s_last) {
        ESP_LOGI(TAG, "USB source %s (CC1 %lu mV, CC2 %lu mV), volume cap %u/32768",
                 sb_power_source_name(src), (unsigned long)cc1, (unsigned long)cc2,
                 (unsigned)sb_power_volume_cap_q15(src));
        s_last = src;
    }
    if (cc1_mv) {
        *cc1_mv = cc1;
    }
    if (cc2_mv) {
        *cc2_mv = cc2;
    }
    return src;
}

uint16_t power_sense_gain_q15(void)
{
    uint32_t cap = sb_power_volume_cap_q15(power_sense_read(NULL, NULL));
    return (uint16_t)(cap * CONFIG_SB_VOLUME_PERCENT / 100u);
}

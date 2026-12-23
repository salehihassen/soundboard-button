#include "player.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "audio_out.h"
#include "board.h"
#include "esp_audio_simple_dec.h"
#include "esp_log.h"
#include "esp_mp3_dec.h"
#include "esp_random.h"
#include "esp_task_wdt.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lamp.h"
#include "led.h"
#include "power_sense.h"
#include "sb_audio.h"
#include "sdkconfig.h"
#include "storage.h"

#define IDLE_POLL_MS 50
#define DETECT_STABLE_POLLS 3   /* 150 ms of stable card-detect level */
#define MOUNT_RETRIES_PER_INSERT 3
#define READ_CHUNK 4096
#define PCM_OUT_INITIAL 4608    /* one MPEG-1 Layer III stereo frame of int16 */
#define PCM_OUT_MAX 16384
#define EMIT_BLOCK 240          /* mono input samples per I2S write */
#define MAX_STALLS 4

#ifdef CONFIG_SB_SHORT_PRESS_STOPS
#define SHORT_PRESS_STOPS 1
#else
#define SHORT_PRESS_STOPS 0
#endif

static const char *TAG = "player";

typedef enum {
    PLAY_DONE = 0,
    PLAY_CANCELLED,
    PLAY_DECODE_ERROR,
    PLAY_IO_ERROR,
    PLAY_CARD_REMOVED,
} play_result_t;

static TaskHandle_t s_task;
static sb_slot_t s_slot;
static portMUX_TYPE s_slot_lock = portMUX_INITIALIZER_UNLOCKED;

static sb_random_t s_rnd;
static sb_card_state_t s_card = SB_CARD_ABSENT;
static bool s_det_stable;
static uint8_t s_det_count;
static bool s_det_changed;
static uint8_t s_mount_tries;
static uint32_t s_last_mount_ms;
static bool s_tried_once;
static bool s_detect_primed;

static uint8_t s_in[READ_CHUNK];
static uint8_t *s_out;
static uint32_t s_out_cap;
static int16_t s_up[EMIT_BLOCK * SB_UPSAMPLE_MAX];
static int16_t s_stereo[EMIT_BLOCK * SB_UPSAMPLE_MAX * 2];
static char s_path[STORAGE_PATH_MAX];

/* ---- latest-wins request slot ------------------------------------------ */

void player_post(sb_request_t req)
{
    portENTER_CRITICAL(&s_slot_lock);
    sb_slot_post(&s_slot, req);
    portEXIT_CRITICAL(&s_slot_lock);
    if (s_task != NULL) {
        xTaskNotifyGive(s_task);
    }
}

static sb_request_t slot_take(void)
{
    portENTER_CRITICAL(&s_slot_lock);
    sb_request_t r = sb_slot_take(&s_slot);
    portEXIT_CRITICAL(&s_slot_lock);
    return r;
}

static bool slot_pending(void)
{
    portENTER_CRITICAL(&s_slot_lock);
    bool p = sb_slot_pending(&s_slot);
    portEXIT_CRITICAL(&s_slot_lock);
    return p;
}

static uint32_t hw_rng(void *ctx)
{
    (void)ctx;
    return esp_random();
}

/* ---- card lifecycle ------------------------------------------------------ */

static sb_led_pattern_id_t idle_pattern(void)
{
    switch (s_card) {
    case SB_CARD_READY:
        return SB_LED_READY;
    case SB_CARD_ERROR:
        return SB_LED_CARD_ERROR;
    case SB_CARD_ABSENT:
    default:
        return SB_LED_NO_CARD;
    }
}

static void try_mount(void)
{
    s_last_mount_ms = board_now_ms();
    s_tried_once = true;
    s_mount_tries++;
    led_set_base(SB_LED_BOOT);

    /* SD init timeouts are bounded by the driver but can add up on a bad
     * card; keep the watchdog from turning that into a reboot loop. */
    esp_task_wdt_delete(NULL);
    esp_err_t err = storage_mount();
    if (err == ESP_OK) {
        err = storage_scan();
    }
    esp_task_wdt_add(NULL);

    if (err == ESP_OK) {
        s_card = SB_CARD_READY;
        s_mount_tries = 0;
        sb_random_reset(&s_rnd);
        if (storage_index()->count == 0) {
            led_flash(SB_LED_EMPTY_FOLDER);
        } else if (CONFIG_SB_LAMP_READY_PULSE_MS > 0) {
            lamp_pulse(CONFIG_SB_LAMP_READY_PULSE_MS); /* "ready" wink */
        }
    } else {
        storage_unmount();
        /* Without a detect switch, "no card" and "bad card" look the same. */
        s_card = board_card_detect_enabled() ? SB_CARD_ERROR : SB_CARD_ABSENT;
    }
    led_set_base(idle_pattern());
}

static void card_lost(void)
{
    storage_unmount();
    /* Card still in the socket but unreadable: show the card error code and
     * let card_service() retry; otherwise wait for (re)insertion. */
    s_card = (board_card_detect_enabled() && board_card_present()) ? SB_CARD_ERROR : SB_CARD_ABSENT;
    s_mount_tries = 0;
    s_last_mount_ms = board_now_ms();
    led_set_base(idle_pattern());
}

static void card_service(void)
{
    uint32_t now = board_now_ms();

    if (board_card_detect_enabled()) {
        bool raw = board_card_present();
        if (raw != s_det_stable) {
            if (++s_det_count >= DETECT_STABLE_POLLS) {
                s_det_stable = raw;
                s_det_count = 0;
                s_det_changed = true;
                ESP_LOGI(TAG, "card %s", raw ? "inserted" : "removed");
            }
        } else {
            s_det_count = 0;
        }
        if (!s_det_stable) {
            if (storage_mounted() || s_card != SB_CARD_ABSENT) {
                card_lost();
            }
            return;
        }
        if (s_det_changed) {
            s_det_changed = false;
            s_mount_tries = 0;
            try_mount();
        } else if (!storage_mounted() && s_mount_tries < MOUNT_RETRIES_PER_INSERT &&
                   (uint32_t)(now - s_last_mount_ms) >= CONFIG_SB_CARD_REMOUNT_INTERVAL_MS) {
            try_mount();
        }
        return;
    }

    /* No detect switch: keep trying to mount while nothing is mounted. */
    if (!storage_mounted() &&
        (!s_tried_once || (uint32_t)(now - s_last_mount_ms) >= CONFIG_SB_CARD_REMOUNT_INTERVAL_MS)) {
        try_mount();
    }
}

/* ---- decode + output ----------------------------------------------------- */

static bool card_still_there(void)
{
    return !board_card_detect_enabled() || board_card_present();
}

/* Returns false if playback must stop (newer request, write failure). */
static bool emit_pcm(int16_t *pcm, size_t frames, uint8_t channels, sb_upsampler_t *up, uint16_t gain)
{
    sb_pcm_downmix(pcm, frames, channels, pcm);
    for (size_t off = 0; off < frames; off += EMIT_BLOCK) {
        size_t n = frames - off < EMIT_BLOCK ? frames - off : EMIT_BLOCK;
        size_t m = sb_upsample(up, pcm + off, n, s_up);
        sb_pcm_gain_to_stereo(s_up, m, gain, s_stereo);
        if (audio_out_write(s_stereo, m) != ESP_OK) {
            ESP_LOGW(TAG, "I2S write timeout");
            return false;
        }
        if (slot_pending()) {
            return false;
        }
    }
    return true;
}

static bool grow_out(uint32_t needed)
{
    if (needed > PCM_OUT_MAX) {
        return false;
    }
    uint8_t *p = realloc(s_out, needed);
    if (p == NULL) {
        return false;
    }
    s_out = p;
    s_out_cap = needed;
    return true;
}

/* *audible reports whether any audio reached the amp before returning. */
static play_result_t play_file(const char *path, bool *audible)
{
    uint32_t t0 = board_now_ms();
    play_result_t result = PLAY_DONE;
    esp_audio_simple_dec_handle_t dec = NULL;
    bool started = false;
    uint8_t channels = 0;
    uint16_t gain = 0;
    unsigned stalls = 0;
    sb_decode_guard_t guard;
    sb_upsampler_t up;

    *audible = false;
    sb_decode_guard_init(&guard);
    sb_upsampler_init(&up, 1);

    FILE *f = fopen(path, "rb");
    if (f == NULL) {
        int e = errno;
        ESP_LOGW(TAG, "open %s: errno %d", path, e);
        if (!card_still_there()) {
            return PLAY_CARD_REMOVED;
        }
        /* If the card stopped answering (removed without a detect switch, or
         * failed) remount; otherwise the problem is specific to this file and
         * must not take the whole card offline. */
        return (e == EIO || !storage_card_responding()) ? PLAY_IO_ERROR : PLAY_DECODE_ERROR;
    }

    esp_audio_simple_dec_cfg_t cfg = {.dec_type = ESP_AUDIO_SIMPLE_DEC_TYPE_MP3};
    if (esp_audio_simple_dec_open(&cfg, &dec) != ESP_AUDIO_ERR_OK) {
        ESP_LOGE(TAG, "decoder open failed");
        fclose(f);
        return PLAY_DECODE_ERROR;
    }

    for (;;) {
        esp_task_wdt_reset();
        if (slot_pending()) {
            result = PLAY_CANCELLED;
            break;
        }
        if (!card_still_there()) {
            result = PLAY_CARD_REMOVED;
            break;
        }
        size_t n = fread(s_in, 1, sizeof s_in, f);
        if (n == 0) {
            if (ferror(f)) {
                result = !card_still_there() ? PLAY_CARD_REMOVED
                         : storage_card_responding() ? PLAY_DECODE_ERROR : PLAY_IO_ERROR;
            }
            break;
        }

        bool eos = n < sizeof s_in;
        if (!eos) {
            /* A file that is an exact multiple of the read size must still
             * flag its last chunk, or the decoder keeps its final frame. */
            int c = fgetc(f);
            eos = c == EOF;
            if (!eos) {
                ungetc(c, f);
            }
        }
        esp_audio_simple_dec_raw_t raw = {.buffer = s_in, .len = (uint32_t)n, .eos = eos};
        while (raw.len > 0 && result == PLAY_DONE) {
            esp_audio_simple_dec_out_t out = {.buffer = s_out, .len = s_out_cap};
            esp_audio_err_t ret = esp_audio_simple_dec_process(dec, &raw, &out);
            if (ret == ESP_AUDIO_ERR_BUFF_NOT_ENOUGH) {
                if (!grow_out(out.needed_size)) {
                    result = PLAY_DECODE_ERROR;
                }
                continue;
            }
            if (ret != ESP_AUDIO_ERR_OK) {
                /* Drop this chunk; the parser resyncs on the next one. */
                if (sb_decode_guard_step(&guard, true, raw.len, 0) == SB_DECODE_ABORT) {
                    result = PLAY_DECODE_ERROR;
                }
                break;
            }
            bool abort_guard = sb_decode_guard_step(&guard, false, raw.consumed, out.decoded_size) == SB_DECODE_ABORT;

            if (out.decoded_size > 0) {
                esp_audio_simple_dec_info_t info = {0};
                esp_audio_simple_dec_get_info(dec, &info);
                if (info.bits_per_sample != 16 || info.channel == 0 || info.channel > 2) {
                    ESP_LOGW(TAG, "unsupported PCM %u bit x%u", info.bits_per_sample, info.channel);
                    result = PLAY_DECODE_ERROR;
                    break;
                }
                if (!started) {
                    sb_rate_plan_t plan;
                    if (!sb_rate_plan(info.sample_rate, &plan)) {
                        ESP_LOGW(TAG, "unsupported sample rate %lu Hz", (unsigned long)info.sample_rate);
                        result = PLAY_DECODE_ERROR;
                        break;
                    }
                    gain = power_sense_gain_q15();
                    if (audio_out_begin(plan.out_rate) != ESP_OK) {
                        result = PLAY_DECODE_ERROR;
                        break;
                    }
                    sb_upsampler_init(&up, plan.factor);
                    started = true;
                    *audible = true;
                    lamp_set_playing(true); /* only for audio that really plays */
                    ESP_LOGI(TAG, "%lu Hz x%u ch -> %lu Hz, gain %u, first audio after %lu ms",
                             (unsigned long)info.sample_rate, info.channel, (unsigned long)plan.out_rate,
                             gain, (unsigned long)(board_now_ms() - t0));
                }
                channels = info.channel;
                size_t frames = out.decoded_size / (sizeof(int16_t) * channels);
                if (!emit_pcm((int16_t *)out.buffer, frames, channels, &up, gain)) {
                    result = slot_pending() ? PLAY_CANCELLED : PLAY_DECODE_ERROR; /* I2S stall, not the card */
                    break;
                }
            }
            if (abort_guard) {
                result = PLAY_DECODE_ERROR;
                break;
            }
            if (raw.consumed == 0 && out.decoded_size == 0) {
                /* No progress: let the next read supply more data, but never
                 * spin on the same bytes. */
                if (++stalls >= MAX_STALLS) {
                    result = PLAY_DECODE_ERROR;
                }
                break;
            }
            stalls = 0;
            raw.len -= raw.consumed;
            raw.buffer += raw.consumed;
        }
        if (result != PLAY_DONE || raw.eos) {
            break;
        }
    }

    if (result == PLAY_DONE && sb_decode_guard_produced_nothing(&guard)) {
        result = PLAY_DECODE_ERROR;
    }
    esp_audio_simple_dec_close(dec);
    fclose(f);
    if (started) {
        audio_out_end(result == PLAY_DONE);
    }
    if (guard.total_errors > 0) {
        ESP_LOGW(TAG, "%lu decoder errors in %s", (unsigned long)guard.total_errors, path);
    }
    return result;
}

static const char *result_name(play_result_t r)
{
    switch (r) {
    case PLAY_DONE:
        return "done";
    case PLAY_CANCELLED:
        return "interrupted";
    case PLAY_DECODE_ERROR:
        return "decode error";
    case PLAY_IO_ERROR:
        return "I/O error";
    case PLAY_CARD_REMOVED:
        return "card removed";
    default:
        return "?";
    }
}

static void handle_request(sb_request_t req)
{
    while (req != SB_REQ_NONE) {
        sb_action_t a = sb_controller_decide(req, s_card, storage_index(), storage_favorite_present(), &s_rnd);
        req = SB_REQ_NONE;

        if (a.kind == SB_ACTION_ERROR) {
            ESP_LOGW(TAG, "request rejected: LED code %u", (unsigned)sb_led_code_blinks(a.error));
            led_flash(a.error);
            return;
        }
        if (a.kind == SB_ACTION_PLAY_FAVORITE) {
            storage_favorite_path(s_path, sizeof s_path);
        } else if (a.kind != SB_ACTION_PLAY_FILE || !storage_sound_path((uint32_t)a.file, s_path, sizeof s_path)) {
            return;
        }

        ESP_LOGI(TAG, "play %s", s_path);
        led_set_base(SB_LED_PLAYING);
        bool audible;
        play_result_t r = play_file(s_path, &audible);
        lamp_set_playing(false);
        led_set_base(idle_pattern());
        ESP_LOGI(TAG, "%s: %s", s_path, result_name(r));

        switch (r) {
        case PLAY_CANCELLED:
            /* The newest gesture, never a stale one. With SHORT_PRESS_STOPS a
             * short press only stops, unless nothing was audible yet (slow
             * open, long ID3 tag): then it picks a new sound, as when idle. */
            req = sb_request_after_cancel(slot_take(), SHORT_PRESS_STOPS && audible);
            break;
        case PLAY_DECODE_ERROR:
            led_flash(SB_LED_DECODE_ERROR);
            break;
        case PLAY_IO_ERROR:
            led_flash(SB_LED_DECODE_ERROR);
            /* Reads failing on a mounted card: remount from scratch. */
            card_lost();
            break;
        case PLAY_CARD_REMOVED:
            card_lost();
            break;
        case PLAY_DONE:
        default:
            break;
        }
    }
}

static void player_task(void *arg)
{
    (void)arg;
    esp_task_wdt_add(NULL);

    for (;;) {
        esp_task_wdt_reset();
        ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(IDLE_POLL_MS));
        if (board_card_detect_enabled() && !s_detect_primed) {
            /* First pass: adopt the current level without debouncing. */
            s_detect_primed = true;
            s_det_stable = board_card_present();
            s_det_changed = s_det_stable;
            ESP_LOGI(TAG, "card %s at boot", s_det_stable ? "present" : "absent");
        }
        card_service();
        handle_request(slot_take());
    }
}

esp_err_t player_start(void)
{
    sb_slot_init(&s_slot);
    sb_random_init(&s_rnd, hw_rng, NULL);

    esp_audio_err_t ar = esp_mp3_dec_register();
    if (ar != ESP_AUDIO_ERR_OK && ar != ESP_AUDIO_ERR_ALREADY_EXIST) {
        ESP_LOGE(TAG, "mp3 register: %d", (int)ar);
        return ESP_FAIL;
    }
    if (!grow_out(PCM_OUT_INITIAL)) {
        return ESP_ERR_NO_MEM;
    }
    BaseType_t ok = xTaskCreatePinnedToCore(player_task, "player", 8192, NULL, 5, &s_task, 1);
    return ok == pdPASS ? ESP_OK : ESP_ERR_NO_MEM;
}

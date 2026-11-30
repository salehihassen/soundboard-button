#include "sb_led.h"

#include <stddef.h>

#define ON 200
#define OFF 200
#define GAP (OFF + 1000)

static const uint16_t s_boot[] = {100, 100};
static const uint16_t s_playing[] = {400, 100};
static const uint16_t s_code1[] = {ON, GAP};
static const uint16_t s_code2[] = {ON, OFF, ON, GAP};
static const uint16_t s_code3[] = {ON, OFF, ON, OFF, ON, GAP};
static const uint16_t s_code4[] = {ON, OFF, ON, OFF, ON, OFF, ON, GAP};
static const uint16_t s_code5[] = {ON, OFF, ON, OFF, ON, OFF, ON, OFF, ON, GAP};

#define STEPS(a) (a), (uint8_t)(sizeof(a) / sizeof((a)[0]))

/* Rounds shown when a persistent (repeat-forever) pattern is flashed as an
 * overlay, e.g. "no card" on a button press: an overlay must always end. */
#define OVERLAY_ROUNDS 2

static const sb_led_pattern_t s_patterns[SB_LED_PATTERN_COUNT] = {
    [SB_LED_OFF] = {NULL, 0, 0, false},
    [SB_LED_BOOT] = {STEPS(s_boot), 0, false},
    [SB_LED_READY] = {NULL, 0, 0, true},
    [SB_LED_PLAYING] = {STEPS(s_playing), 0, false},
    [SB_LED_NO_CARD] = {STEPS(s_code1), 0, false},
    [SB_LED_CARD_ERROR] = {STEPS(s_code5), 0, false},
    [SB_LED_EMPTY_FOLDER] = {STEPS(s_code2), 2, false},
    [SB_LED_NO_FAVORITE] = {STEPS(s_code3), 2, false},
    [SB_LED_DECODE_ERROR] = {STEPS(s_code4), 2, false},
};

const sb_led_pattern_t *sb_led_pattern(sb_led_pattern_id_t id)
{
    if ((unsigned)id >= SB_LED_PATTERN_COUNT) {
        id = SB_LED_OFF;
    }
    return &s_patterns[id];
}

uint8_t sb_led_code_blinks(sb_led_pattern_id_t id)
{
    switch (id) {
    case SB_LED_NO_CARD:
    case SB_LED_CARD_ERROR:
    case SB_LED_EMPTY_FOLDER:
    case SB_LED_NO_FAVORITE:
    case SB_LED_DECODE_ERROR:
        return (uint8_t)((sb_led_pattern(id)->step_count + 1) / 2);
    default:
        return 0;
    }
}

bool sb_led_level(const sb_led_pattern_t *p, uint32_t elapsed_ms, bool *done)
{
    uint32_t period = 0;
    uint32_t t;
    uint8_t i;

    if (done) {
        *done = false;
    }
    if (p->step_count == 0) {
        return p->idle_level;
    }
    for (i = 0; i < p->step_count; i++) {
        period += p->steps_ms[i];
    }
    if (p->repeats != 0 && elapsed_ms >= period * p->repeats) {
        if (done) {
            *done = true;
        }
        return false;
    }
    t = elapsed_ms % period;
    for (i = 0; i < p->step_count; i++) {
        if (t < p->steps_ms[i]) {
            return (i % 2) == 0;
        }
        t -= p->steps_ms[i];
    }
    return false;
}

void sb_led_state_init(sb_led_state_t *s, sb_led_pattern_id_t base, uint32_t now_ms)
{
    s->base = base;
    s->base_start_ms = now_ms;
    s->overlay = SB_LED_OFF;
    s->overlay_start_ms = now_ms;
}

void sb_led_set_base(sb_led_state_t *s, sb_led_pattern_id_t base, uint32_t now_ms)
{
    if (s->base != base) {
        s->base = base;
        s->base_start_ms = now_ms;
    }
}

void sb_led_flash(sb_led_state_t *s, sb_led_pattern_id_t overlay, uint32_t now_ms)
{
    s->overlay = overlay;
    s->overlay_start_ms = now_ms;
}

bool sb_led_state_level(sb_led_state_t *s, uint32_t now_ms)
{
    if (s->overlay != SB_LED_OFF) {
        bool done;
        sb_led_pattern_t once = *sb_led_pattern(s->overlay);
        if (once.repeats == 0) {
            once.repeats = OVERLAY_ROUNDS;
        }
        bool level = sb_led_level(&once, now_ms - s->overlay_start_ms, &done);
        if (!done) {
            return level;
        }
        s->overlay = SB_LED_OFF;
        s->base_start_ms = now_ms;
    }
    return sb_led_level(sb_led_pattern(s->base), now_ms - s->base_start_ms, NULL);
}

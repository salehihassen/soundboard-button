/*
 * LED indication patterns. A pattern is a list of alternating on/off step
 * durations starting with "on", repeated `repeats` times (0 = forever).
 *
 * Persistent states (shown until the condition changes):
 *   BOOT          fast blink 100/100 ms        mounting / scanning
 *   READY         solid on                     idle, card indexed
 *   PLAYING       blink 400 on / 100 off       audio playing
 *   NO_CARD       1 blink, pause, repeat       card absent
 *   CARD_ERROR    5 blinks, pause, repeat      card present but mount failed
 * One-shot error codes (2 rounds, then back to the persistent state):
 *   EMPTY_FOLDER  2 blinks                     short press, no eligible sounds
 *   NO_FAVORITE   3 blinks                     long press, favorite.mp3 absent
 *   DECODE_ERROR  4 blinks                     file unreadable/corrupt/unsupported
 * Code blinks are 200 ms on / 200 ms off with a 1000 ms gap between rounds.
 * Any pattern flashed as an overlay ends after 2 rounds, including the
 * persistent ones (e.g. NO_CARD flashed when the button is pressed).
 */
#ifndef SB_LED_H
#define SB_LED_H

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    SB_LED_OFF = 0,
    SB_LED_BOOT,
    SB_LED_READY,
    SB_LED_PLAYING,
    SB_LED_NO_CARD,
    SB_LED_CARD_ERROR,
    SB_LED_EMPTY_FOLDER,
    SB_LED_NO_FAVORITE,
    SB_LED_DECODE_ERROR,
    SB_LED_PATTERN_COUNT,
} sb_led_pattern_id_t;

typedef struct {
    const uint16_t *steps_ms; /* on, off, on, off, ... */
    uint8_t step_count;       /* 0 = constant level `idle_level` */
    uint8_t repeats;          /* 0 = forever */
    bool idle_level;          /* level for constant patterns */
} sb_led_pattern_t;

const sb_led_pattern_t *sb_led_pattern(sb_led_pattern_id_t id);

/* Number of blinks in a code pattern (for docs/tests); 0 for non-code patterns. */
uint8_t sb_led_code_blinks(sb_led_pattern_id_t id);

/* Level at `elapsed_ms` since the pattern started. *done (optional) is set
 * true once a finite pattern has completed all its repeats. */
bool sb_led_level(const sb_led_pattern_t *p, uint32_t elapsed_ms, bool *done);

/* Persistent pattern plus an optional one-shot overlay. */
typedef struct {
    sb_led_pattern_id_t base;
    uint32_t base_start_ms;
    sb_led_pattern_id_t overlay; /* SB_LED_OFF when none */
    uint32_t overlay_start_ms;
} sb_led_state_t;

void sb_led_state_init(sb_led_state_t *s, sb_led_pattern_id_t base, uint32_t now_ms);
void sb_led_set_base(sb_led_state_t *s, sb_led_pattern_id_t base, uint32_t now_ms);
void sb_led_flash(sb_led_state_t *s, sb_led_pattern_id_t overlay, uint32_t now_ms);
bool sb_led_state_level(sb_led_state_t *s, uint32_t now_ms);

#ifdef __cplusplus
}
#endif

#endif

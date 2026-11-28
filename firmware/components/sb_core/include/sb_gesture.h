/*
 * Button debounce + gesture recognition (portable, no ESP-IDF dependencies).
 *
 * Feed the raw (already polarity-corrected) button level and a monotonic
 * millisecond timestamp at a steady rate (1-2 ms on target). The recogniser:
 *   - accepts a level change only after it has been stable for
 *     SB_GESTURE_DEBOUNCE_MS (both edges);
 *   - timestamps each accepted edge with the start of its stable run, so the
 *     held duration reflects the physical press, not the debounce delay;
 *   - emits SB_GESTURE_LONG exactly once when the press has lasted
 *     SB_GESTURE_LONG_MS, without waiting for release;
 *   - emits SB_GESTURE_SHORT on the accepted release of a press that lasted
 *     less than SB_GESTURE_LONG_MS;
 *   - emits nothing on the down edge or on release after a LONG.
 * If the button is already pressed at init, it is ignored until released.
 */
#ifndef SB_GESTURE_H
#define SB_GESTURE_H

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define SB_GESTURE_DEBOUNCE_MS 20u
#define SB_GESTURE_LONG_MS 500u

typedef enum {
    SB_GESTURE_NONE = 0,
    SB_GESTURE_SHORT,
    SB_GESTURE_LONG,
} sb_gesture_t;

typedef struct {
    bool stable;            /* debounced level: true = pressed */
    bool raw;               /* last raw sample */
    uint32_t raw_since_ms;  /* time the current raw run started */
    uint32_t press_ms;      /* start of the accepted press */
    bool armed;             /* false until a debounced release has been seen */
    bool long_fired;        /* LONG already emitted for the current press */
} sb_gesture_state_t;

void sb_gesture_init(sb_gesture_state_t *g, bool pressed, uint32_t now_ms);

/* Process one sample; returns at most one gesture per call. */
sb_gesture_t sb_gesture_update(sb_gesture_state_t *g, bool pressed, uint32_t now_ms);

#ifdef __cplusplus
}
#endif

#endif

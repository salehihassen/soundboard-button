#include "sb_gesture.h"

void sb_gesture_init(sb_gesture_state_t *g, bool pressed, uint32_t now_ms)
{
    g->stable = pressed;
    g->raw = pressed;
    g->raw_since_ms = now_ms;
    g->press_ms = now_ms;
    g->armed = !pressed;
    g->long_fired = false;
}

sb_gesture_t sb_gesture_update(sb_gesture_state_t *g, bool pressed, uint32_t now_ms)
{
    if (pressed != g->raw) {
        g->raw = pressed;
        g->raw_since_ms = now_ms;
    }

    /* Unsigned subtraction keeps this correct across the 32-bit ms wrap. */
    if (g->raw != g->stable && (uint32_t)(now_ms - g->raw_since_ms) >= SB_GESTURE_DEBOUNCE_MS) {
        g->stable = g->raw;
        if (g->stable) {
            g->press_ms = g->raw_since_ms;
            g->long_fired = false;
        } else {
            bool was_armed = g->armed;
            g->armed = true;
            if (was_armed && !g->long_fired &&
                (uint32_t)(g->raw_since_ms - g->press_ms) < SB_GESTURE_LONG_MS) {
                return SB_GESTURE_SHORT;
            }
            return SB_GESTURE_NONE;
        }
    }

    if (g->stable && g->armed && !g->long_fired) {
        /* While a release is still being debounced, the press ended when
         * the raw level changed; do not credit the bounce window as held. */
        uint32_t held_until = g->raw ? now_ms : g->raw_since_ms;
        if ((uint32_t)(held_until - g->press_ms) >= SB_GESTURE_LONG_MS) {
            g->long_fired = true;
            return SB_GESTURE_LONG;
        }
    }
    return SB_GESTURE_NONE;
}

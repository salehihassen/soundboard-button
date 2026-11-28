#include "harness.h"
#include "sb_gesture.h"

#define MAX_EVENTS 16

typedef struct {
    sb_gesture_state_t g;
    uint32_t now;
    int n;
    sb_gesture_t ev[MAX_EVENTS];
    uint32_t at[MAX_EVENTS];
} sim_t;

static void sim_init(sim_t *s, uint32_t start)
{
    s->now = start;
    s->n = 0;
    sb_gesture_init(&s->g, false, start);
}

/* Hold `pressed` for `ms` milliseconds, sampling every 1 ms. */
static void hold(sim_t *s, int pressed, uint32_t ms)
{
    uint32_t i;
    for (i = 0; i < ms; i++) {
        sb_gesture_t e = sb_gesture_update(&s->g, pressed != 0, s->now);
        if (e != SB_GESTURE_NONE && s->n < MAX_EVENTS) {
            s->ev[s->n] = e;
            s->at[s->n] = s->now;
            s->n++;
        }
        s->now++;
    }
}

static void press_for(uint32_t held_ms, sim_t *s)
{
    sim_init(s, 1000);
    hold(s, 0, 50);
    hold(s, 1, held_ms);
    hold(s, 0, 100);
}

static void test_499_is_short_on_release(void)
{
    sim_t s;
    press_for(499, &s);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_SHORT);
    /* Emitted on the debounced release: release edge 1549 + 20 ms. */
    CHECK_EQ(s.at[0], 1050 + 499 + SB_GESTURE_DEBOUNCE_MS);
}

static void test_500_is_long_at_threshold(void)
{
    sim_t s;
    press_for(500, &s);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_LONG);
    CHECK_EQ(s.at[0], 1050 + 500);
}

static void test_501_is_long_without_waiting_for_release(void)
{
    sim_t s;
    press_for(501, &s);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_LONG);
    CHECK_EQ(s.at[0], 1050 + 500);
}

static void test_long_hold_fires_once_and_release_is_silent(void)
{
    sim_t s;
    press_for(5000, &s);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_LONG);
}

static void test_nothing_on_down_edge(void)
{
    sim_t s;
    sim_init(&s, 0);
    hold(&s, 0, 10);
    hold(&s, 1, 400); /* still held, well past debounce */
    CHECK_EQ(s.n, 0);
}

/*
 * A level is accepted once it is still observed SB_GESTURE_DEBOUNCE_MS after
 * its first sample. hold(..., n) gives n samples at 1 ms, spanning n-1 ms.
 */
static void test_debounce_20ms_boundary(void)
{
    sim_t s;
    /* Observed pressed from t=50 to t=69 (19 ms): rejected as a glitch. */
    sim_init(&s, 0);
    hold(&s, 0, 50);
    hold(&s, 1, SB_GESTURE_DEBOUNCE_MS);
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 0);

    /* Observed pressed from t=50 to t=70 (20 ms): accepted as a press. */
    sim_init(&s, 0);
    hold(&s, 0, 50);
    hold(&s, 1, SB_GESTURE_DEBOUNCE_MS + 1);
    CHECK(s.g.stable);
    CHECK_EQ(s.g.press_ms, 50);
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_SHORT);
    /* Release first seen at t=71, accepted 20 ms later. */
    CHECK_EQ(s.at[0], 71 + SB_GESTURE_DEBOUNCE_MS);

    /* Release glitch of 19 ms during a hold does not end the press. */
    sim_init(&s, 0);
    hold(&s, 0, 50);
    hold(&s, 1, 100);
    hold(&s, 0, SB_GESTURE_DEBOUNCE_MS);
    CHECK(s.g.stable);
    hold(&s, 1, 100);
    CHECK_EQ(s.n, 0);
}

static void test_bounce_on_both_edges(void)
{
    sim_t s;
    int i;
    sim_init(&s, 0);
    hold(&s, 0, 50);
    for (i = 0; i < 5; i++) { /* press bounce: 2 ms on / 1 ms off */
        hold(&s, 1, 2);
        hold(&s, 0, 1);
    }
    hold(&s, 1, 200);
    for (i = 0; i < 5; i++) { /* release bounce */
        hold(&s, 0, 2);
        hold(&s, 1, 3);
    }
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_SHORT);
}

static void test_release_glitch_during_long_hold(void)
{
    /* A sub-debounce dropout while held must not split the press. */
    sim_t s;
    sim_init(&s, 0);
    hold(&s, 0, 50);
    hold(&s, 1, 300);
    hold(&s, 0, 5);
    hold(&s, 1, 300);
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_LONG);
}

static void test_release_bounce_straddling_threshold(void)
{
    /* Raw release at 499 ms: release is pending while the 500 ms mark
     * passes, so LONG must not fire and the result is SHORT. */
    sim_t s;
    sim_init(&s, 0);
    hold(&s, 0, 50);
    hold(&s, 1, 499);
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_SHORT);
}

static void test_repeated_holds(void)
{
    sim_t s;
    int i;
    sim_init(&s, 0);
    for (i = 0; i < 10; i++) {
        hold(&s, 0, 100);
        hold(&s, 1, 800);
    }
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 10);
    for (i = 0; i < s.n; i++) {
        CHECK_EQ(s.ev[i], SB_GESTURE_LONG);
    }
}

static void test_rapid_short_presses(void)
{
    sim_t s;
    int i;
    sim_init(&s, 0);
    for (i = 0; i < 8; i++) {
        hold(&s, 0, 40);
        hold(&s, 1, 60);
    }
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 8);
    for (i = 0; i < s.n; i++) {
        CHECK_EQ(s.ev[i], SB_GESTURE_SHORT);
    }
}

static void test_held_at_boot_is_ignored(void)
{
    sim_t s;
    s.now = 0;
    s.n = 0;
    sb_gesture_init(&s.g, true, 0);
    hold(&s, 1, 2000);
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 0);
    hold(&s, 1, 100); /* next press works normally */
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_SHORT);
}

static void test_ms_counter_wraparound(void)
{
    sim_t s;
    sim_init(&s, UINT32_MAX - 300);
    hold(&s, 0, 50);
    hold(&s, 1, 600); /* crosses the 32-bit wrap */
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_LONG);

    sim_init(&s, UINT32_MAX - 100);
    hold(&s, 0, 50);
    hold(&s, 1, 200);
    hold(&s, 0, 100);
    CHECK_EQ(s.n, 1);
    CHECK_EQ(s.ev[0], SB_GESTURE_SHORT);
}

static void test_2ms_polling(void)
{
    /* Target may poll every 2 ms; thresholds still hold within one period. */
    sb_gesture_state_t g;
    uint32_t t;
    int shorts = 0, longs = 0;
    sb_gesture_init(&g, false, 0);
    for (t = 0; t < 2000; t += 2) {
        int pressed = (t >= 100 && t < 598) || (t >= 1000 && t < 1502);
        sb_gesture_t e = sb_gesture_update(&g, pressed, t);
        shorts += e == SB_GESTURE_SHORT;
        longs += e == SB_GESTURE_LONG;
    }
    CHECK_EQ(shorts, 1);
    CHECK_EQ(longs, 1);
}

int main(void)
{
    RUN(test_499_is_short_on_release);
    RUN(test_500_is_long_at_threshold);
    RUN(test_501_is_long_without_waiting_for_release);
    RUN(test_long_hold_fires_once_and_release_is_silent);
    RUN(test_nothing_on_down_edge);
    RUN(test_debounce_20ms_boundary);
    RUN(test_bounce_on_both_edges);
    RUN(test_release_glitch_during_long_hold);
    RUN(test_release_bounce_straddling_threshold);
    RUN(test_repeated_holds);
    RUN(test_rapid_short_presses);
    RUN(test_held_at_boot_is_ignored);
    RUN(test_ms_counter_wraparound);
    RUN(test_2ms_polling);
    DONE();
}

#include <string.h>

#include "harness.h"
#include "sb_controller.h"

static sb_index_entry_t storage[8];

static void make_index(sb_index_t *idx, unsigned n)
{
    static const char *names[] = {"airhorn.mp3", "applause.mp3", "surprise.mp3", "boing.mp3"};
    unsigned i;
    sb_index_init(idx, storage, 8);
    for (i = 0; i < n; i++) {
        sb_index_add(idx, names[i], 0);
    }
}

static void test_slot_latest_wins(void)
{
    sb_slot_t s;
    sb_slot_init(&s);
    CHECK(!sb_slot_pending(&s));
    CHECK_EQ(sb_slot_take(&s), SB_REQ_NONE);

    sb_slot_post(&s, SB_REQ_RANDOM);
    sb_slot_post(&s, SB_REQ_RANDOM);
    sb_slot_post(&s, SB_REQ_FAVORITE);
    CHECK(sb_slot_pending(&s));
    CHECK_EQ(sb_slot_take(&s), SB_REQ_FAVORITE); /* only the latest survives */
    CHECK(!sb_slot_pending(&s));
    CHECK_EQ(sb_slot_take(&s), SB_REQ_NONE);     /* nothing stale queued */
    CHECK_EQ(s.dropped, 2);
    CHECK_EQ(s.seq, 3);

    sb_slot_post(&s, SB_REQ_NONE); /* ignored */
    CHECK(!sb_slot_pending(&s));
}

static void test_gesture_mapping(void)
{
    CHECK_EQ(sb_request_from_gesture(SB_GESTURE_SHORT), SB_REQ_RANDOM);
    CHECK_EQ(sb_request_from_gesture(SB_GESTURE_LONG), SB_REQ_FAVORITE);
    CHECK_EQ(sb_request_from_gesture(SB_GESTURE_NONE), SB_REQ_NONE);

    CHECK_EQ(sb_request_after_cancel(SB_REQ_RANDOM, true), SB_REQ_NONE);
    CHECK_EQ(sb_request_after_cancel(SB_REQ_FAVORITE, true), SB_REQ_FAVORITE);
    CHECK_EQ(sb_request_after_cancel(SB_REQ_RANDOM, false), SB_REQ_RANDOM);
    CHECK_EQ(sb_request_after_cancel(SB_REQ_FAVORITE, false), SB_REQ_FAVORITE);
    CHECK_EQ(sb_request_after_cancel(SB_REQ_NONE, true), SB_REQ_NONE);
    CHECK_EQ(sb_request_after_cancel(SB_REQ_NONE, false), SB_REQ_NONE);
}

static void test_decide_card_states(void)
{
    uint32_t seed = 1;
    sb_random_t r;
    sb_index_t idx;
    sb_action_t a;
    sb_random_init(&r, test_rng, &seed);
    make_index(&idx, 3);

    a = sb_controller_decide(SB_REQ_RANDOM, SB_CARD_ABSENT, &idx, true, &r);
    CHECK_EQ(a.kind, SB_ACTION_ERROR);
    CHECK_EQ(a.error, SB_LED_NO_CARD);
    a = sb_controller_decide(SB_REQ_FAVORITE, SB_CARD_ERROR, &idx, true, &r);
    CHECK_EQ(a.kind, SB_ACTION_ERROR);
    CHECK_EQ(a.error, SB_LED_CARD_ERROR);
    a = sb_controller_decide(SB_REQ_NONE, SB_CARD_READY, &idx, true, &r);
    CHECK_EQ(a.kind, SB_ACTION_NONE);
}

static void test_decide_empty_one_multiple(void)
{
    uint32_t seed = 9;
    sb_random_t r;
    sb_index_t idx;
    sb_action_t a;
    int i;
    sb_random_init(&r, test_rng, &seed);

    make_index(&idx, 0);
    a = sb_controller_decide(SB_REQ_RANDOM, SB_CARD_READY, &idx, true, &r);
    CHECK_EQ(a.kind, SB_ACTION_ERROR);
    CHECK_EQ(a.error, SB_LED_EMPTY_FOLDER);
    /* Favorite still works with an empty folder. */
    a = sb_controller_decide(SB_REQ_FAVORITE, SB_CARD_READY, &idx, true, &r);
    CHECK_EQ(a.kind, SB_ACTION_PLAY_FAVORITE);

    make_index(&idx, 1);
    for (i = 0; i < 5; i++) {
        a = sb_controller_decide(SB_REQ_RANDOM, SB_CARD_READY, &idx, false, &r);
        CHECK_EQ(a.kind, SB_ACTION_PLAY_FILE);
        CHECK_EQ(a.file, 0);
    }

    make_index(&idx, 4);
    sb_random_reset(&r);
    {
        int32_t last = -1;
        int seen[4] = {0};
        for (i = 0; i < 120; i++) {
            a = sb_controller_decide(SB_REQ_RANDOM, SB_CARD_READY, &idx, false, &r);
            CHECK_EQ(a.kind, SB_ACTION_PLAY_FILE);
            CHECK(a.file >= 0 && a.file < 4);
            CHECK(a.file != last);
            if (a.file >= 0 && a.file < 4) {
                seen[a.file]++;
            }
            last = a.file;
        }
        for (i = 0; i < 4; i++) {
            CHECK(seen[i] > 0);
        }
    }
}

static void test_favorite_absent_never_plays_random(void)
{
    uint32_t seed = 3;
    sb_random_t r;
    sb_index_t idx;
    sb_action_t a;
    sb_random_init(&r, test_rng, &seed);
    make_index(&idx, 3);
    a = sb_controller_decide(SB_REQ_FAVORITE, SB_CARD_READY, &idx, false, &r);
    CHECK_EQ(a.kind, SB_ACTION_ERROR);
    CHECK_EQ(a.error, SB_LED_NO_FAVORITE);
    CHECK_EQ(r.previous, SB_RANDOM_NONE); /* RNG state untouched */
}

/*
 * End-to-end simulation of the target task split: an input "task" samples
 * the button each ms and posts to the slot; a player "task" plays files in
 * 10 ms decode chunks and checks the slot after every chunk.
 */
typedef struct {
    sb_action_t playing;
    bool active;
    uint32_t remaining_ms;
    int started;
    int cancelled;
    int completed;
    bool tap_stops;
    uint32_t start_delay_ms; /* open + first decode before audio (0 = instant) */
    uint32_t delay_ms;
    bool audible;
    sb_action_kind_t started_kinds[16];
} player_sim_t;

static void player_tick(player_sim_t *p, sb_slot_t *slot, sb_index_t *idx, sb_random_t *r, bool fav)
{
    sb_request_t req = SB_REQ_NONE;

    if (p->active && sb_slot_pending(slot)) {
        p->active = false; /* close file, stop decoder, zero I2S */
        p->cancelled++;
        req = sb_request_after_cancel(sb_slot_take(slot), p->tap_stops && p->audible);
    } else if (!p->active) {
        req = sb_slot_take(slot);
    }
    if (!p->active) {
        sb_action_t a = sb_controller_decide(req, SB_CARD_READY, idx, fav, r);
        if (a.kind == SB_ACTION_PLAY_FILE || a.kind == SB_ACTION_PLAY_FAVORITE) {
            p->playing = a;
            p->active = true;
            p->remaining_ms = 3000;
            p->delay_ms = p->start_delay_ms;
            p->audible = p->delay_ms == 0;
            if (p->started < 16) {
                p->started_kinds[p->started] = a.kind;
            }
            p->started++;
        }
        return;
    }
    if (!p->audible) {
        if (p->delay_ms <= 10) {
            p->audible = true;
        } else {
            p->delay_ms -= 10;
        }
        return;
    }
    if (p->remaining_ms <= 10) {
        p->active = false;
        p->completed++;
    } else {
        p->remaining_ms -= 10;
    }
}

static void test_gesture_during_playback_interrupts(void)
{
    uint32_t seed = 77;
    sb_random_t r;
    sb_index_t idx;
    sb_slot_t slot;
    sb_gesture_state_t g;
    player_sim_t p;
    uint32_t t;

    memset(&p, 0, sizeof p);
    p.tap_stops = false; /* old behaviour: a short press interrupts with a new sound */
    sb_random_init(&r, test_rng, &seed);
    make_index(&idx, 3);
    sb_slot_init(&slot);
    sb_gesture_init(&g, false, 0);

    for (t = 0; t < 8000; t++) {
        /* short at 100..250, long at 1000..1800 (during first sound), short at 2500..2600 */
        bool pressed = (t >= 100 && t < 250) || (t >= 1000 && t < 1800) || (t >= 2500 && t < 2600);
        sb_slot_post(&slot, sb_request_from_gesture(sb_gesture_update(&g, pressed, t)));
        if (t % 10 == 0) {
            player_tick(&p, &slot, &idx, &r, true);
        }
    }
    CHECK_EQ(p.started, 3);
    CHECK_EQ(p.started_kinds[0], SB_ACTION_PLAY_FILE);
    CHECK_EQ(p.started_kinds[1], SB_ACTION_PLAY_FAVORITE); /* at 500 ms into hold */
    CHECK_EQ(p.started_kinds[2], SB_ACTION_PLAY_FILE);
    CHECK_EQ(p.cancelled, 2);
    CHECK_EQ(p.completed, 1);
    CHECK_EQ(slot.dropped, 0);
}

static void test_short_press_during_playback_stops(void)
{
    uint32_t seed = 77;
    sb_random_t r;
    sb_index_t idx;
    sb_slot_t slot;
    sb_gesture_state_t g;
    player_sim_t p;
    uint32_t t;

    memset(&p, 0, sizeof p);
    p.tap_stops = true;
    sb_random_init(&r, test_rng, &seed);
    make_index(&idx, 3);
    sb_slot_init(&slot);
    sb_gesture_init(&g, false, 0);

    for (t = 0; t < 9000; t++) {
        /* short plays; long switches to the favorite; short stops it;
         * short plays again; a short 300 ms later stops that too */
        bool pressed = (t >= 100 && t < 250) || (t >= 1000 && t < 1800) || (t >= 2500 && t < 2600) ||
                       (t >= 3000 && t < 3100) || (t >= 3300 && t < 3400);
        sb_slot_post(&slot, sb_request_from_gesture(sb_gesture_update(&g, pressed, t)));
        if (t % 10 == 0) {
            player_tick(&p, &slot, &idx, &r, true);
        }
    }
    CHECK_EQ(p.started, 3);
    CHECK_EQ(p.started_kinds[0], SB_ACTION_PLAY_FILE);
    CHECK_EQ(p.started_kinds[1], SB_ACTION_PLAY_FAVORITE);
    CHECK_EQ(p.started_kinds[2], SB_ACTION_PLAY_FILE);
    CHECK_EQ(p.cancelled, 3);
    CHECK_EQ(p.completed, 0);
    CHECK(!p.active);
    CHECK_EQ(slot.dropped, 0);
}

static void test_short_press_before_audio_picks_again(void)
{
    /* A slow open: the second tap lands before any audio, so it must not be
     * swallowed as a stop. */
    uint32_t seed = 9;
    sb_random_t r;
    sb_index_t idx;
    sb_slot_t slot;
    sb_gesture_state_t g;
    player_sim_t p;
    uint32_t t;

    memset(&p, 0, sizeof p);
    p.tap_stops = true;
    p.start_delay_ms = 400;
    sb_random_init(&r, test_rng, &seed);
    make_index(&idx, 3);
    sb_slot_init(&slot);
    sb_gesture_init(&g, false, 0);

    for (t = 0; t < 1500; t++) {
        bool pressed = (t >= 100 && t < 150) || (t >= 250 && t < 300);
        sb_slot_post(&slot, sb_request_from_gesture(sb_gesture_update(&g, pressed, t)));
        if (t % 10 == 0) {
            player_tick(&p, &slot, &idx, &r, true);
        }
    }
    CHECK_EQ(p.started, 2);
    CHECK_EQ(p.cancelled, 1);
    CHECK(p.active);
    CHECK(p.audible);
}

static void test_burst_while_busy_keeps_only_latest(void)
{
    /* Player blocked (e.g. slow card open) while three gestures arrive. */
    uint32_t seed = 5;
    sb_random_t r;
    sb_index_t idx;
    sb_slot_t slot;
    player_sim_t p;
    memset(&p, 0, sizeof p);
    sb_random_init(&r, test_rng, &seed);
    make_index(&idx, 3);
    sb_slot_init(&slot);

    sb_slot_post(&slot, SB_REQ_RANDOM);
    sb_slot_post(&slot, SB_REQ_RANDOM);
    sb_slot_post(&slot, SB_REQ_FAVORITE);
    player_tick(&p, &slot, &idx, &r, true);
    player_tick(&p, &slot, &idx, &r, true);
    CHECK_EQ(p.started, 1);
    CHECK_EQ(p.started_kinds[0], SB_ACTION_PLAY_FAVORITE);
    CHECK_EQ(slot.dropped, 2);
}

static void test_led_patterns(void)
{
    bool done;
    const sb_led_pattern_t *ready = sb_led_pattern(SB_LED_READY);
    const sb_led_pattern_t *fav = sb_led_pattern(SB_LED_NO_FAVORITE);
    sb_led_state_t s;

    CHECK(sb_led_level(ready, 0, &done) && !done);
    CHECK(sb_led_level(ready, 123456, NULL));
    CHECK(!sb_led_level(sb_led_pattern(SB_LED_OFF), 5, NULL));

    CHECK_EQ(sb_led_code_blinks(SB_LED_NO_CARD), 1);
    CHECK_EQ(sb_led_code_blinks(SB_LED_EMPTY_FOLDER), 2);
    CHECK_EQ(sb_led_code_blinks(SB_LED_NO_FAVORITE), 3);
    CHECK_EQ(sb_led_code_blinks(SB_LED_DECODE_ERROR), 4);
    CHECK_EQ(sb_led_code_blinks(SB_LED_CARD_ERROR), 5);
    CHECK_EQ(sb_led_code_blinks(SB_LED_READY), 0);

    /* 3 blinks: on 0-199, off 200-399, on 400-599, ..., on 800-999, gap. */
    CHECK(sb_led_level(fav, 0, NULL));
    CHECK(!sb_led_level(fav, 200, NULL));
    CHECK(sb_led_level(fav, 400, NULL));
    CHECK(sb_led_level(fav, 999, NULL));
    CHECK(!sb_led_level(fav, 1000, NULL));
    CHECK(!sb_led_level(fav, 2199, NULL));
    CHECK(sb_led_level(fav, 2200, &done) && !done); /* second round */
    sb_led_level(fav, 4400, &done);
    CHECK(done);

    /* Count rising edges over a full one-shot: 2 rounds x 3 blinks. */
    {
        uint32_t t;
        int edges = 0;
        bool prev = false;
        for (t = 0; t < 6000; t++) {
            bool l = sb_led_level(fav, t, NULL);
            edges += (l && !prev);
            prev = l;
        }
        CHECK_EQ(edges, 6);
    }

    /* Overlay returns to the base pattern when finished. */
    sb_led_state_init(&s, SB_LED_READY, 0);
    sb_led_flash(&s, SB_LED_DECODE_ERROR, 100);
    CHECK(sb_led_state_level(&s, 100));
    CHECK(!sb_led_state_level(&s, 300));
    CHECK(sb_led_state_level(&s, 100 + 10000));
    CHECK_EQ(s.overlay, SB_LED_OFF);
}

/* Regression (review F-06): flashing a persistent pattern (NO_CARD on a press
 * without a card) must end, so READY/PLAYING show again afterwards. */
static void test_persistent_overlay_expires(void)
{
    static const sb_led_pattern_id_t persistent[] = {SB_LED_NO_CARD, SB_LED_CARD_ERROR};
    for (size_t i = 0; i < sizeof persistent / sizeof persistent[0]; i++) {
        sb_led_state_t s;
        sb_led_state_init(&s, SB_LED_NO_CARD, 0);
        sb_led_flash(&s, persistent[i], 100);
        sb_led_set_base(&s, SB_LED_READY, 200); /* card inserted meanwhile */
        (void)sb_led_state_level(&s, 100 + 30000);
        CHECK_EQ(s.overlay, SB_LED_OFF);
        CHECK(sb_led_state_level(&s, 100 + 30001)); /* READY = solid on */
    }
}

int main(void)
{
    RUN(test_slot_latest_wins);
    RUN(test_gesture_mapping);
    RUN(test_decide_card_states);
    RUN(test_decide_empty_one_multiple);
    RUN(test_favorite_absent_never_plays_random);
    RUN(test_gesture_during_playback_interrupts);
    RUN(test_short_press_during_playback_stops);
    RUN(test_short_press_before_audio_picks_again);
    RUN(test_burst_while_busy_keeps_only_latest);
    RUN(test_led_patterns);
    RUN(test_persistent_overlay_expires);
    DONE();
}

#include "harness.h"
#include "sb_lamp.h"

static const sb_lamp_cfg_t CFG = {.max_permille = 800, .idle_permille = 0, .fade_in_ms = 100, .fade_out_ms = 400};

static void test_starts_off_and_fades_in(void)
{
    sb_lamp_t l;
    sb_lamp_init(&l, &CFG, 1000);
    CHECK_EQ(sb_lamp_level(&l, 1000), 0);
    CHECK_EQ(sb_lamp_level(&l, 5000), 0);

    sb_lamp_set_playing(&l, true, 2000);
    CHECK_EQ(sb_lamp_level(&l, 2000), 0);
    CHECK_EQ(sb_lamp_level(&l, 2050), 400);
    CHECK_EQ(sb_lamp_level(&l, 2100), 800);
    CHECK_EQ(sb_lamp_level(&l, 9000), 800);
}

static void test_fades_out_monotonically(void)
{
    sb_lamp_t l;
    sb_lamp_init(&l, &CFG, 0);
    sb_lamp_set_playing(&l, true, 0);
    sb_lamp_set_playing(&l, false, 1000);
    uint16_t prev = sb_lamp_level(&l, 1000);
    CHECK_EQ(prev, 800);
    for (uint32_t t = 1000; t <= 1500; t += 10) {
        uint16_t v = sb_lamp_level(&l, t);
        CHECK(v <= prev);
        prev = v;
    }
    CHECK_EQ(sb_lamp_level(&l, 1200), 400);
    CHECK_EQ(sb_lamp_level(&l, 1400), 0);
}

static void test_interrupted_fade_does_not_jump(void)
{
    sb_lamp_t l;
    sb_lamp_init(&l, &CFG, 0);
    sb_lamp_set_playing(&l, true, 0);
    sb_lamp_set_playing(&l, false, 1000);
    uint16_t mid = sb_lamp_level(&l, 1100); /* 600 */
    CHECK_EQ(mid, 600);
    sb_lamp_set_playing(&l, true, 1100); /* latest-wins: next sound starts */
    CHECK_EQ(sb_lamp_level(&l, 1100), mid);
    CHECK_EQ(sb_lamp_level(&l, 1200), 800);
}

static void test_pulse_holds_then_fades(void)
{
    sb_lamp_t l;
    sb_lamp_init(&l, &CFG, 0);
    sb_lamp_pulse(&l, 150, 500);
    CHECK_EQ(sb_lamp_level(&l, 500), 800);
    CHECK_EQ(sb_lamp_level(&l, 649), 800);
    CHECK_EQ(sb_lamp_level(&l, 850), 400);
    CHECK_EQ(sb_lamp_level(&l, 1050), 0);
}

static void test_idle_glow_and_clamping(void)
{
    sb_lamp_cfg_t c = {.max_permille = 5000, .idle_permille = 6000, .fade_in_ms = 0, .fade_out_ms = 0};
    sb_lamp_t l;
    sb_lamp_init(&l, &c, 0);
    CHECK_EQ(l.cfg.max_permille, SB_LAMP_FULL);
    CHECK_EQ(l.cfg.idle_permille, SB_LAMP_FULL);

    sb_lamp_cfg_t glow = {.max_permille = 1000, .idle_permille = 200, .fade_in_ms = 0, .fade_out_ms = 0};
    sb_lamp_init(&l, &glow, 0);
    CHECK_EQ(sb_lamp_level(&l, 0), 200); /* zero-length fade lands immediately */
    sb_lamp_set_playing(&l, true, 10);
    CHECK_EQ(sb_lamp_level(&l, 10), 1000);
    sb_lamp_set_playing(&l, false, 20);
    CHECK_EQ(sb_lamp_level(&l, 20), 200);
}

static void test_timer_wrap(void)
{
    sb_lamp_t l;
    sb_lamp_init(&l, &CFG, UINT32_MAX - 49);
    sb_lamp_set_playing(&l, true, UINT32_MAX - 49);
    CHECK_EQ(sb_lamp_level(&l, 0), 400); /* 50 ms later, across the wrap */
    CHECK_EQ(sb_lamp_level(&l, 50), 800);
}

static void test_duty_gamma(void)
{
    CHECK_EQ(sb_lamp_duty(0, 1023), 0);
    CHECK_EQ(sb_lamp_duty(1000, 1023), 1023);
    CHECK_EQ(sb_lamp_duty(2000, 1023), 1023);
    CHECK_EQ(sb_lamp_duty(500, 1000), 250);
    uint32_t prev = 0;
    for (uint16_t v = 0; v <= 1000; v++) {
        uint32_t d = sb_lamp_duty(v, 1023);
        CHECK(d >= prev);
        prev = d;
    }
}

int main(void)
{
    RUN(test_starts_off_and_fades_in);
    RUN(test_fades_out_monotonically);
    RUN(test_interrupted_fade_does_not_jump);
    RUN(test_pulse_holds_then_fades);
    RUN(test_idle_glow_and_clamping);
    RUN(test_timer_wrap);
    RUN(test_duty_gamma);
    DONE();
}

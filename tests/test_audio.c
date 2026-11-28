#include "harness.h"
#include "sb_audio.h"

static void test_rate_plan(void)
{
    static const uint32_t direct[] = {8000, 16000, 32000, 44100, 48000, 88200, 96000};
    sb_rate_plan_t p;
    unsigned i;
    for (i = 0; i < sizeof direct / sizeof direct[0]; i++) {
        CHECK(sb_rate_plan(direct[i], &p));
        CHECK_EQ(p.out_rate, direct[i]);
        CHECK_EQ(p.factor, 1);
    }
    CHECK(sb_rate_plan(22050, &p));
    CHECK_EQ(p.out_rate, 44100);
    CHECK_EQ(p.factor, 2);
    CHECK(sb_rate_plan(24000, &p));
    CHECK_EQ(p.out_rate, 48000);
    CHECK_EQ(p.factor, 2);
    CHECK(sb_rate_plan(11025, &p));
    CHECK_EQ(p.out_rate, 44100);
    CHECK_EQ(p.factor, 4);
    CHECK(sb_rate_plan(12000, &p));
    CHECK_EQ(p.out_rate, 48000);
    CHECK_EQ(p.factor, 4);

    CHECK(!sb_rate_plan(0, &p));
    CHECK(!sb_rate_plan(64000, &p));
    CHECK(!sb_rate_plan(44000, &p));
    CHECK(!sb_rate_plan(192000, &p));
}

static void test_upsample_linear(void)
{
    sb_upsampler_t u;
    int16_t in[3] = {0, 400, -400};
    int16_t out[12];
    size_t n;

    sb_upsampler_init(&u, 4);
    n = sb_upsample(&u, in, 3, out);
    CHECK_EQ(n, 12);
    /* First sample primes the state (held), then ramps between inputs. */
    CHECK_EQ(out[0], 0);
    CHECK_EQ(out[3], 0);
    CHECK_EQ(out[4], 100);
    CHECK_EQ(out[5], 200);
    CHECK_EQ(out[6], 300);
    CHECK_EQ(out[7], 400);
    CHECK_EQ(out[9], 0);
    CHECK_EQ(out[11], -400);

    /* State carries across calls (no discontinuity between chunks). */
    in[0] = 0;
    n = sb_upsample(&u, in, 1, out);
    CHECK_EQ(n, 4);
    CHECK_EQ(out[0], -300);
    CHECK_EQ(out[3], 0);

    sb_upsampler_init(&u, 1);
    in[0] = 7;
    in[1] = -9;
    CHECK_EQ(sb_upsample(&u, in, 2, out), 2);
    CHECK_EQ(out[0], 7);
    CHECK_EQ(out[1], -9);

    sb_upsampler_init(&u, 9); /* invalid factor -> passthrough */
    CHECK_EQ(u.factor, 1);
}

static void test_upsample_extremes_no_overflow(void)
{
    sb_upsampler_t u;
    int16_t in[2] = {INT16_MIN, INT16_MAX};
    int16_t out[8];
    sb_upsampler_init(&u, 4);
    sb_upsample(&u, in, 2, out);
    CHECK_EQ(out[3], INT16_MIN);
    CHECK_EQ(out[7], INT16_MAX);
    CHECK(out[4] > INT16_MIN && out[6] < INT16_MAX);
}

static void test_downmix(void)
{
    int16_t st[6] = {100, 300, -200, -400, INT16_MAX, INT16_MAX};
    int16_t mono[3];
    CHECK_EQ(sb_pcm_downmix(st, 3, 2, mono), 3);
    CHECK_EQ(mono[0], 200);
    CHECK_EQ(mono[1], -300);
    CHECK_EQ(mono[2], INT16_MAX);

    /* In-place */
    CHECK_EQ(sb_pcm_downmix(st, 3, 2, st), 3);
    CHECK_EQ(st[0], 200);
    CHECK_EQ(st[1], -300);

    int16_t m[2] = {5, 6};
    int16_t o[2];
    sb_pcm_downmix(m, 2, 1, o);
    CHECK_EQ(o[0], 5);
    CHECK_EQ(o[1], 6);
}

static void test_gain_to_both_slots(void)
{
    int16_t mono[3] = {1000, -1000, INT16_MIN};
    int16_t out[6];
    sb_pcm_gain_to_stereo(mono, 3, 16384, out); /* 0.5 */
    CHECK_EQ(out[0], 500);
    CHECK_EQ(out[1], 500);
    CHECK_EQ(out[2], -500);
    CHECK_EQ(out[3], -500);
    CHECK_EQ(out[4], INT16_MIN / 2);
    CHECK_EQ(out[5], INT16_MIN / 2);

    sb_pcm_gain_to_stereo(mono, 3, 32768, out); /* unity */
    CHECK_EQ(out[0], 1000);
    CHECK_EQ(out[4], INT16_MIN);

    /* In-place expansion: buffer holds mono in its first half. */
    int16_t buf[6] = {10, 20, 30, 0, 0, 0};
    sb_pcm_gain_to_stereo(buf, 3, 32768, buf);
    CHECK_EQ(buf[0], 10);
    CHECK_EQ(buf[1], 10);
    CHECK_EQ(buf[2], 20);
    CHECK_EQ(buf[3], 20);
    CHECK_EQ(buf[4], 30);
    CHECK_EQ(buf[5], 30);
}

static void test_decode_guard_corrupt_file(void)
{
    sb_decode_guard_t g;
    unsigned i;
    sb_decode_verdict_t v = SB_DECODE_CONTINUE;

    /* Consecutive decoder errors abort after a bounded number of tries. */
    sb_decode_guard_init(&g);
    for (i = 0; i < SB_DECODE_MAX_CONSECUTIVE_ERRORS && v == SB_DECODE_CONTINUE; i++) {
        v = sb_decode_guard_step(&g, true, 512, 0);
    }
    CHECK_EQ(v, SB_DECODE_ABORT);
    CHECK_EQ(i, SB_DECODE_MAX_CONSECUTIVE_ERRORS);
    CHECK(sb_decode_guard_produced_nothing(&g));

    /* Garbage that the parser silently skips: bounded by bytes. */
    sb_decode_guard_init(&g);
    v = SB_DECODE_CONTINUE;
    for (i = 0; v == SB_DECODE_CONTINUE && i < 100000; i++) {
        v = sb_decode_guard_step(&g, false, 4096, 0);
    }
    CHECK_EQ(v, SB_DECODE_ABORT);
    CHECK_EQ(i, SB_DECODE_MAX_BYTES_WITHOUT_OUTPUT / 4096);
}

static void test_decode_guard_recovers(void)
{
    sb_decode_guard_t g;
    unsigned i;
    sb_decode_guard_init(&g);
    /* Occasional errors between good frames never accumulate. */
    for (i = 0; i < 1000; i++) {
        bool err = (i % 3) == 0;
        CHECK_EQ(sb_decode_guard_step(&g, err, 400, err ? 0 : 4608), SB_DECODE_CONTINUE);
    }
    CHECK(!sb_decode_guard_produced_nothing(&g));
}

int main(void)
{
    RUN(test_rate_plan);
    RUN(test_upsample_linear);
    RUN(test_upsample_extremes_no_overflow);
    RUN(test_downmix);
    RUN(test_gain_to_both_slots);
    RUN(test_decode_guard_corrupt_file);
    RUN(test_decode_guard_recovers);
    DONE();
}

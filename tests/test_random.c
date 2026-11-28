#include "harness.h"
#include "sb_random.h"

static uint32_t seq_rng_values[64];
static int seq_rng_pos;
static uint32_t seq_rng(void *ctx)
{
    (void)ctx;
    return seq_rng_values[seq_rng_pos++];
}

static void test_empty_returns_none(void)
{
    uint32_t seed = 1;
    sb_random_t r;
    sb_random_init(&r, test_rng, &seed);
    CHECK_EQ(sb_random_pick(&r, 0), SB_RANDOM_NONE);
}

static void test_single_file_may_repeat(void)
{
    uint32_t seed = 7;
    sb_random_t r;
    int i;
    sb_random_init(&r, test_rng, &seed);
    for (i = 0; i < 20; i++) {
        CHECK_EQ(sb_random_pick(&r, 1), 0);
    }
}

static void check_no_repeat_all_eligible(uint32_t count, int picks, uint32_t seed)
{
    sb_random_t r;
    int hist[64] = {0};
    int32_t last = SB_RANDOM_NONE;
    int repeats = 0, out_of_range = 0, i;
    uint32_t f;
    sb_random_init(&r, test_rng, &seed);
    for (i = 0; i < picks; i++) {
        int32_t p = sb_random_pick(&r, count);
        if (p < 0 || (uint32_t)p >= count) {
            out_of_range++;
            continue;
        }
        repeats += (p == last);
        hist[p]++;
        last = p;
    }
    CHECK_EQ(out_of_range, 0);
    CHECK_EQ(repeats, 0);
    for (f = 0; f < count; f++) {
        CHECK(hist[f] > 0);
    }
}

static void test_two_files_alternate(void)
{
    check_no_repeat_all_eligible(2, 100, 3);
}

static void test_no_immediate_repeat_100_selections(void)
{
    check_no_repeat_all_eligible(3, 100, 12345);
    check_no_repeat_all_eligible(5, 100, 99);
    check_no_repeat_all_eligible(10, 150, 42);
}

static void test_roughly_uniform(void)
{
    /* With the no-repeat rule each of N files should get ~1/N of picks. */
    enum { N = 8, PICKS = 80000 };
    uint32_t seed = 2024;
    sb_random_t r;
    int hist[N] = {0};
    int i;
    sb_random_init(&r, test_rng, &seed);
    for (i = 0; i < PICKS; i++) {
        hist[sb_random_pick(&r, N)]++;
    }
    for (i = 0; i < N; i++) {
        CHECK(hist[i] > PICKS / N * 9 / 10);
        CHECK(hist[i] < PICKS / N * 11 / 10);
    }
}

static void test_skip_over_previous_mapping(void)
{
    /* Draws in [0, count-1) skip over the previous pick. */
    sb_random_t r;
    seq_rng_pos = 0;
    seq_rng_values[0] = 1; /* first pick: 1 % 4 = 1 */
    seq_rng_values[1] = 0; /* prev 1: draw 0 -> file 0 */
    seq_rng_values[2] = 1; /* prev 0: draw 1 -> file 2 */
    seq_rng_values[3] = 2; /* prev 2: draw 2 -> file 3 */
    sb_random_init(&r, seq_rng, NULL);
    CHECK_EQ(sb_random_pick(&r, 4), 1);
    CHECK_EQ(sb_random_pick(&r, 4), 0);
    CHECK_EQ(sb_random_pick(&r, 4), 2);
    CHECK_EQ(sb_random_pick(&r, 4), 3);
}

static void test_rejection_sampling_rejects_top_bucket(void)
{
    sb_random_t r;
    seq_rng_pos = 0;
    seq_rng_values[0] = UINT32_MAX; /* in the partial bucket for bound 3: rejected */
    seq_rng_values[1] = 5;
    sb_random_init(&r, seq_rng, NULL);
    CHECK_EQ(sb_random_below(&r, 3), 2);
    CHECK_EQ(seq_rng_pos, 2);
}

static void test_reset_and_shrunk_index(void)
{
    uint32_t seed = 5;
    sb_random_t r;
    sb_random_init(&r, test_rng, &seed);
    r.previous = 9; /* previous index no longer exists after a rescan */
    CHECK(sb_random_pick(&r, 3) < 3);
    sb_random_reset(&r);
    CHECK_EQ(r.previous, SB_RANDOM_NONE);
}

int main(void)
{
    RUN(test_empty_returns_none);
    RUN(test_single_file_may_repeat);
    RUN(test_two_files_alternate);
    RUN(test_no_immediate_repeat_100_selections);
    RUN(test_roughly_uniform);
    RUN(test_skip_over_previous_mapping);
    RUN(test_rejection_sampling_rejects_top_bucket);
    RUN(test_reset_and_shrunk_index);
    DONE();
}

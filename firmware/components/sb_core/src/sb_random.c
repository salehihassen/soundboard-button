#include "sb_random.h"

void sb_random_init(sb_random_t *r, sb_rng_fn rng, void *rng_ctx)
{
    r->previous = SB_RANDOM_NONE;
    r->rng = rng;
    r->rng_ctx = rng_ctx;
}

void sb_random_reset(sb_random_t *r)
{
    r->previous = SB_RANDOM_NONE;
}

uint32_t sb_random_below(sb_random_t *r, uint32_t bound)
{
    /* Reject the top partial bucket so every value is equally likely. */
    uint32_t limit = UINT32_MAX - (UINT32_MAX % bound);
    uint32_t x;
    do {
        x = r->rng(r->rng_ctx);
    } while (x >= limit);
    return x % bound;
}

int32_t sb_random_pick(sb_random_t *r, uint32_t count)
{
    int32_t pick;
    if (count == 0) {
        return SB_RANDOM_NONE;
    }
    if (count == 1) {
        pick = 0;
    } else if (r->previous >= 0 && (uint32_t)r->previous < count) {
        /* Draw from the count-1 other files and skip over the previous one. */
        pick = (int32_t)sb_random_below(r, count - 1);
        if (pick >= r->previous) {
            pick++;
        }
    } else {
        pick = (int32_t)sb_random_below(r, count);
    }
    r->previous = pick;
    return pick;
}

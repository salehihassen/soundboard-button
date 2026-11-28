/*
 * Uniform random selection that never repeats the previous pick when more
 * than one candidate exists. The RNG is injected so tests are deterministic
 * (target uses esp_random()).
 */
#ifndef SB_RANDOM_H
#define SB_RANDOM_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef uint32_t (*sb_rng_fn)(void *ctx);

#define SB_RANDOM_NONE (-1)

typedef struct {
    int32_t previous; /* SB_RANDOM_NONE when there is no previous pick */
    sb_rng_fn rng;
    void *rng_ctx;
} sb_random_t;

void sb_random_init(sb_random_t *r, sb_rng_fn rng, void *rng_ctx);

/* Forget the previous pick (call after the file index is rebuilt). */
void sb_random_reset(sb_random_t *r);

/* Uniform integer in [0, bound) by rejection sampling; bound must be > 0. */
uint32_t sb_random_below(sb_random_t *r, uint32_t bound);

/* Pick an index in [0, count). Returns SB_RANDOM_NONE when count == 0. */
int32_t sb_random_pick(sb_random_t *r, uint32_t count);

#ifdef __cplusplus
}
#endif

#endif

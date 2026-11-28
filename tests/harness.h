/* Minimal self-contained test harness (no external fetches). */
#ifndef SB_TEST_HARNESS_H
#define SB_TEST_HARNESS_H

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static int g_failures;
static int g_checks;
static int g_tests;
static const char *g_current;

#define CHECK(cond)                                                                       \
    do {                                                                                  \
        g_checks++;                                                                       \
        if (!(cond)) {                                                                    \
            g_failures++;                                                                 \
            fprintf(stderr, "%s:%d: [%s] CHECK failed: %s\n", __FILE__, __LINE__,         \
                    g_current, #cond);                                                    \
        }                                                                                 \
    } while (0)

#define CHECK_EQ(a, b)                                                                    \
    do {                                                                                  \
        long long _a = (long long)(a), _b = (long long)(b);                               \
        g_checks++;                                                                       \
        if (_a != _b) {                                                                   \
            g_failures++;                                                                 \
            fprintf(stderr, "%s:%d: [%s] CHECK_EQ failed: %s == %s (%lld vs %lld)\n",     \
                    __FILE__, __LINE__, g_current, #a, #b, _a, _b);                       \
        }                                                                                 \
    } while (0)

#define RUN(fn)                                                                           \
    do {                                                                                  \
        int _before = g_failures;                                                         \
        g_current = #fn;                                                                  \
        g_tests++;                                                                        \
        fn();                                                                             \
        printf("%s %s\n", g_failures == _before ? "PASS" : "FAIL", #fn);                  \
    } while (0)

#define DONE()                                                                            \
    do {                                                                                  \
        printf("%d tests, %d checks, %d failures\n", g_tests, g_checks, g_failures);      \
        return g_failures ? EXIT_FAILURE : EXIT_SUCCESS;                                  \
    } while (0)

/* Deterministic xorshift32 RNG for injection. */
static inline uint32_t test_rng(void *ctx)
{
    uint32_t *s = (uint32_t *)ctx;
    uint32_t x = *s;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *s = x;
    return x;
}

#endif

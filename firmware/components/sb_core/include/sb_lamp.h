/*
 * Arcade button lamp brightness (J5, driven by GPIO16 PWM through Q1).
 *
 * Levels are perceived brightness in permille (0..1000). The lamp fades
 * linearly in that space between an idle level (default off) and a playing
 * level (the configured maximum); sb_lamp_duty() applies a gamma-2 curve to
 * turn a level into a PWM duty, so fades look even to the eye.
 *
 *   sb_lamp_set_playing(true)   fade to max over fade_in_ms
 *   sb_lamp_set_playing(false)  fade to idle over fade_out_ms
 *   sb_lamp_pulse(hold_ms)      jump to max, hold, then fade to idle
 *
 * A new request always starts from the level shown at that moment, so an
 * interrupted fade never jumps.
 */
#ifndef SB_LAMP_H
#define SB_LAMP_H

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define SB_LAMP_FULL 1000u

typedef struct {
    uint16_t max_permille;  /* level while playing; clamped to SB_LAMP_FULL */
    uint16_t idle_permille; /* level when idle; clamped to max_permille */
    uint16_t fade_in_ms;
    uint16_t fade_out_ms;
} sb_lamp_cfg_t;

typedef struct {
    sb_lamp_cfg_t cfg;
    uint16_t from;      /* level at change_ms */
    uint16_t target;
    uint16_t fade_ms;
    uint32_t change_ms; /* fade starts here; level holds `from` before it */
} sb_lamp_t;

void sb_lamp_init(sb_lamp_t *l, const sb_lamp_cfg_t *cfg, uint32_t now_ms);
void sb_lamp_set_playing(sb_lamp_t *l, bool playing, uint32_t now_ms);
void sb_lamp_pulse(sb_lamp_t *l, uint32_t hold_ms, uint32_t now_ms);

/* Perceived level (permille) at now_ms. */
uint16_t sb_lamp_level(const sb_lamp_t *l, uint32_t now_ms);

/* PWM duty for a level, gamma 2: duty_max * (level / 1000)^2. */
uint32_t sb_lamp_duty(uint16_t level_permille, uint32_t duty_max);

#ifdef __cplusplus
}
#endif

#endif

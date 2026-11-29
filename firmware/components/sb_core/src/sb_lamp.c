#include "sb_lamp.h"

static void start_fade(sb_lamp_t *l, uint16_t target, uint32_t start_ms, uint32_t now_ms)
{
    l->from = sb_lamp_level(l, now_ms);
    l->target = target;
    l->fade_ms = target > l->from ? l->cfg.fade_in_ms : l->cfg.fade_out_ms;
    l->change_ms = start_ms;
}

void sb_lamp_init(sb_lamp_t *l, const sb_lamp_cfg_t *cfg, uint32_t now_ms)
{
    l->cfg = *cfg;
    if (l->cfg.max_permille > SB_LAMP_FULL) {
        l->cfg.max_permille = SB_LAMP_FULL;
    }
    if (l->cfg.idle_permille > l->cfg.max_permille) {
        l->cfg.idle_permille = l->cfg.max_permille;
    }
    /* Start dark and fade up to the idle level (usually off: nothing to do). */
    l->from = 0;
    l->target = l->cfg.idle_permille;
    l->fade_ms = l->cfg.fade_in_ms;
    l->change_ms = now_ms;
}

void sb_lamp_set_playing(sb_lamp_t *l, bool playing, uint32_t now_ms)
{
    start_fade(l, playing ? l->cfg.max_permille : l->cfg.idle_permille, now_ms, now_ms);
}

void sb_lamp_pulse(sb_lamp_t *l, uint32_t hold_ms, uint32_t now_ms)
{
    l->from = l->cfg.max_permille;
    l->target = l->cfg.idle_permille;
    l->fade_ms = l->cfg.fade_out_ms;
    l->change_ms = now_ms + hold_ms;
}

uint16_t sb_lamp_level(const sb_lamp_t *l, uint32_t now_ms)
{
    int32_t elapsed = (int32_t)(now_ms - l->change_ms); /* wrap-safe */
    if (elapsed <= 0) {
        return elapsed < 0 || l->fade_ms > 0 ? l->from : l->target;
    }
    if ((uint32_t)elapsed >= l->fade_ms) {
        return l->target;
    }
    int32_t span = (int32_t)l->target - (int32_t)l->from;
    return (uint16_t)((int32_t)l->from + span * elapsed / (int32_t)l->fade_ms);
}

uint32_t sb_lamp_duty(uint16_t level_permille, uint32_t duty_max)
{
    if (level_permille >= SB_LAMP_FULL) {
        return duty_max;
    }
    uint64_t sq = (uint64_t)level_permille * level_permille;
    return (uint32_t)(sq * duty_max / ((uint64_t)SB_LAMP_FULL * SB_LAMP_FULL));
}

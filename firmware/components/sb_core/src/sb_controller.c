#include "sb_controller.h"

void sb_slot_init(sb_slot_t *s)
{
    s->pending = SB_REQ_NONE;
    s->seq = 0;
    s->dropped = 0;
}

void sb_slot_post(sb_slot_t *s, sb_request_t req)
{
    if (req == SB_REQ_NONE) {
        return;
    }
    if (s->pending != SB_REQ_NONE) {
        s->dropped++;
    }
    s->pending = req;
    s->seq++;
}

sb_request_t sb_slot_take(sb_slot_t *s)
{
    sb_request_t r = s->pending;
    s->pending = SB_REQ_NONE;
    return r;
}

bool sb_slot_pending(const sb_slot_t *s)
{
    return s->pending != SB_REQ_NONE;
}

sb_request_t sb_request_from_gesture(sb_gesture_t g)
{
    switch (g) {
    case SB_GESTURE_SHORT:
        return SB_REQ_RANDOM;
    case SB_GESTURE_LONG:
        return SB_REQ_FAVORITE;
    case SB_GESTURE_NONE:
    default:
        return SB_REQ_NONE;
    }
}

sb_request_t sb_request_after_cancel(sb_request_t req, bool tap_stops)
{
    return (tap_stops && req == SB_REQ_RANDOM) ? SB_REQ_NONE : req;
}

static sb_action_t error_action(sb_led_pattern_id_t code)
{
    sb_action_t a = {SB_ACTION_ERROR, SB_RANDOM_NONE, code};
    return a;
}

sb_action_t sb_controller_decide(sb_request_t req, sb_card_state_t card, const sb_index_t *idx,
                                 bool favorite_present, sb_random_t *rnd)
{
    sb_action_t a = {SB_ACTION_NONE, SB_RANDOM_NONE, SB_LED_OFF};

    if (req == SB_REQ_NONE) {
        return a;
    }
    if (card == SB_CARD_ABSENT) {
        return error_action(SB_LED_NO_CARD);
    }
    if (card == SB_CARD_ERROR) {
        return error_action(SB_LED_CARD_ERROR);
    }
    if (req == SB_REQ_FAVORITE) {
        /* Never substitute a random sound for a missing favorite. */
        if (!favorite_present) {
            return error_action(SB_LED_NO_FAVORITE);
        }
        a.kind = SB_ACTION_PLAY_FAVORITE;
        return a;
    }
    if (idx == NULL || idx->count == 0) {
        return error_action(SB_LED_EMPTY_FOLDER);
    }
    a.kind = SB_ACTION_PLAY_FILE;
    a.file = sb_random_pick(rnd, idx->count);
    return a;
}

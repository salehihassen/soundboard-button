/*
 * Playback controller logic.
 *
 * Gestures become requests in a single-slot, latest-wins mailbox: posting
 * overwrites any request the player has not yet taken, so stale presses are
 * never queued. The player polls sb_slot_pending() between decode chunks
 * and abandons the current file as soon as a newer request exists;
 * sb_request_after_cancel() then says what, if anything, plays next.
 *
 * sb_slot_t has no locking of its own; on target every access is wrapped in
 * a critical section (see main/player.c). The decision function is pure.
 */
#ifndef SB_CONTROLLER_H
#define SB_CONTROLLER_H

#include <stdbool.h>
#include <stdint.h>

#include "sb_gesture.h"
#include "sb_index.h"
#include "sb_led.h"
#include "sb_random.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    SB_REQ_NONE = 0,
    SB_REQ_RANDOM,
    SB_REQ_FAVORITE,
} sb_request_t;

typedef struct {
    sb_request_t pending;
    uint32_t seq;      /* incremented on every post */
    uint32_t dropped;  /* requests overwritten before being taken */
} sb_slot_t;

void sb_slot_init(sb_slot_t *s);
void sb_slot_post(sb_slot_t *s, sb_request_t req);
sb_request_t sb_slot_take(sb_slot_t *s);
bool sb_slot_pending(const sb_slot_t *s);

sb_request_t sb_request_from_gesture(sb_gesture_t g);

/* The request to act on after `req` cancelled playback. With tap_stops, a
 * short press only stops the sound (the next press plays a new one); a long
 * press still switches to the favorite. Pass tap_stops false if the
 * cancelled sound was not audible yet. */
sb_request_t sb_request_after_cancel(sb_request_t req, bool tap_stops);

typedef enum {
    SB_CARD_ABSENT = 0,
    SB_CARD_ERROR, /* inserted but not mountable */
    SB_CARD_READY,
} sb_card_state_t;

typedef enum {
    SB_ACTION_NONE = 0,
    SB_ACTION_PLAY_FILE,     /* play idx entry `file` */
    SB_ACTION_PLAY_FAVORITE, /* play favorite.mp3 */
    SB_ACTION_ERROR,         /* show `error` LED code, play nothing */
} sb_action_kind_t;

typedef struct {
    sb_action_kind_t kind;
    int32_t file;
    sb_led_pattern_id_t error;
} sb_action_t;

sb_action_t sb_controller_decide(sb_request_t req, sb_card_state_t card, const sb_index_t *idx,
                                 bool favorite_present, sb_random_t *rnd);

#ifdef __cplusplus
}
#endif

#endif

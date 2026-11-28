/*
 * USB Type-C sink power policy.
 *
 * Each CC pin has a 5.1 kOhm Rd to ground; the source's Rp pulls the active
 * CC pin up to a voltage that advertises its current capability. Sink-side
 * detection thresholds (USB Type-C spec, vRd ranges with Rd = 5.1 kOhm):
 *   < 200 mV        vRa / open   (not attached on this pin)
 *   200 .. 659 mV   Default USB  (500 mA USB2 / 900 mA USB3)
 *   660 .. 1229 mV  1.5 A @ 5 V
 *   >= 1230 mV      3.0 A @ 5 V
 * Only one CC pin is connected through the cable, so the policy uses the
 * higher of CC1/CC2. If neither pin is above 200 mV (legacy A-to-C cable
 * with no Rp, or the sense divider not fitted) the policy falls back to
 * Default USB, which is the safe assumption.
 *
 * The class maps to a digital volume cap (Q15 gain applied to PCM). These
 * caps are provisional engineering values pending bench current measurement.
 */
#ifndef SB_POWER_H
#define SB_POWER_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define SB_CC_VRD_CONNECT_MV 200u
#define SB_CC_VRD_USB_MAX_MV 660u /* first mV value that is NOT default */
#define SB_CC_VRD_1A5_MAX_MV 1230u /* first mV value that is 3.0 A */

typedef enum {
    SB_USB_SOURCE_UNKNOWN = 0, /* no Rp detected on either pin */
    SB_USB_SOURCE_DEFAULT,
    SB_USB_SOURCE_1A5,
    SB_USB_SOURCE_3A0,
} sb_usb_source_t;

/* Volume caps, Q15 (32768 = unity). */
#define SB_VOLUME_CAP_DEFAULT_Q15 8192u  /* -12 dB */
#define SB_VOLUME_CAP_1A5_Q15 16384u     /*  -6 dB */
#define SB_VOLUME_CAP_3A0_Q15 26214u     /* ~-1.9 dB, leaves headroom vs clipping */

sb_usb_source_t sb_power_classify_pin(uint32_t cc_mv);
sb_usb_source_t sb_power_classify(uint32_t cc1_mv, uint32_t cc2_mv);
uint16_t sb_power_volume_cap_q15(sb_usb_source_t src);
const char *sb_power_source_name(sb_usb_source_t src);

#ifdef __cplusplus
}
#endif

#endif

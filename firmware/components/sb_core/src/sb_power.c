#include "sb_power.h"

sb_usb_source_t sb_power_classify_pin(uint32_t cc_mv)
{
    if (cc_mv < SB_CC_VRD_CONNECT_MV) {
        return SB_USB_SOURCE_UNKNOWN;
    }
    if (cc_mv < SB_CC_VRD_USB_MAX_MV) {
        return SB_USB_SOURCE_DEFAULT;
    }
    if (cc_mv < SB_CC_VRD_1A5_MAX_MV) {
        return SB_USB_SOURCE_1A5;
    }
    return SB_USB_SOURCE_3A0;
}

sb_usb_source_t sb_power_classify(uint32_t cc1_mv, uint32_t cc2_mv)
{
    return sb_power_classify_pin(cc1_mv > cc2_mv ? cc1_mv : cc2_mv);
}

uint16_t sb_power_volume_cap_q15(sb_usb_source_t src)
{
    switch (src) {
    case SB_USB_SOURCE_3A0:
        return SB_VOLUME_CAP_3A0_Q15;
    case SB_USB_SOURCE_1A5:
        return SB_VOLUME_CAP_1A5_Q15;
    case SB_USB_SOURCE_DEFAULT:
    case SB_USB_SOURCE_UNKNOWN:
    default:
        return SB_VOLUME_CAP_DEFAULT_Q15;
    }
}

const char *sb_power_source_name(sb_usb_source_t src)
{
    switch (src) {
    case SB_USB_SOURCE_3A0:
        return "3.0A";
    case SB_USB_SOURCE_1A5:
        return "1.5A";
    case SB_USB_SOURCE_DEFAULT:
        return "default";
    case SB_USB_SOURCE_UNKNOWN:
    default:
        return "unknown";
    }
}

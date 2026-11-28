#include "harness.h"
#include "sb_power.h"

static void test_pin_thresholds(void)
{
    CHECK_EQ(sb_power_classify_pin(0), SB_USB_SOURCE_UNKNOWN);
    CHECK_EQ(sb_power_classify_pin(199), SB_USB_SOURCE_UNKNOWN);
    CHECK_EQ(sb_power_classify_pin(200), SB_USB_SOURCE_DEFAULT);
    CHECK_EQ(sb_power_classify_pin(420), SB_USB_SOURCE_DEFAULT); /* typical default Rp */
    CHECK_EQ(sb_power_classify_pin(659), SB_USB_SOURCE_DEFAULT);
    CHECK_EQ(sb_power_classify_pin(660), SB_USB_SOURCE_1A5);
    CHECK_EQ(sb_power_classify_pin(920), SB_USB_SOURCE_1A5); /* typical 1.5 A Rp */
    CHECK_EQ(sb_power_classify_pin(1229), SB_USB_SOURCE_1A5);
    CHECK_EQ(sb_power_classify_pin(1230), SB_USB_SOURCE_3A0);
    CHECK_EQ(sb_power_classify_pin(1680), SB_USB_SOURCE_3A0); /* typical 3 A Rp */
    CHECK_EQ(sb_power_classify_pin(2040), SB_USB_SOURCE_3A0);
    CHECK_EQ(sb_power_classify_pin(3300), SB_USB_SOURCE_3A0);
}

static void test_max_of_cc1_cc2(void)
{
    CHECK_EQ(sb_power_classify(0, 0), SB_USB_SOURCE_UNKNOWN);
    CHECK_EQ(sb_power_classify(1680, 0), SB_USB_SOURCE_3A0);
    CHECK_EQ(sb_power_classify(0, 1680), SB_USB_SOURCE_3A0);
    CHECK_EQ(sb_power_classify(920, 30), SB_USB_SOURCE_1A5);
    CHECK_EQ(sb_power_classify(30, 420), SB_USB_SOURCE_DEFAULT);
    CHECK_EQ(sb_power_classify(420, 1680), SB_USB_SOURCE_3A0);
}

static void test_volume_caps_monotonic(void)
{
    uint16_t unk = sb_power_volume_cap_q15(SB_USB_SOURCE_UNKNOWN);
    uint16_t def = sb_power_volume_cap_q15(SB_USB_SOURCE_DEFAULT);
    uint16_t a15 = sb_power_volume_cap_q15(SB_USB_SOURCE_1A5);
    uint16_t a30 = sb_power_volume_cap_q15(SB_USB_SOURCE_3A0);
    CHECK_EQ(unk, def); /* unknown is treated as the safe default */
    CHECK(def < a15);
    CHECK(a15 < a30);
    CHECK(a30 <= 32768);
    CHECK(def > 0);
}

int main(void)
{
    RUN(test_pin_thresholds);
    RUN(test_max_of_cc1_cc2);
    RUN(test_volume_caps_monotonic);
    DONE();
}

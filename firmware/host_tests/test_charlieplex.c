#include "board.h"
#include "charlieplex.h"
#include "check.h"

/* Independent oracle: the values that light each slot, written out by hand from the board design. */
static const struct charlieplex_pattern expected_patterns[BOARD_SLOT_COUNT] = {
    { 0x21, 0x00 }, { 0x01, 0x02 }, { 0x01, 0x20 }, { 0x12, 0x00 },
    { 0x10, 0x02 }, { 0x10, 0x20 }, { 0x02, 0x01 }, { 0x20, 0x01 },
    { 0x00, 0x21 }, { 0x02, 0x10 }, { 0x20, 0x10 }, { 0x00, 0x12 },
    { 0x48, 0x00 }, { 0x08, 0x04 }, { 0x08, 0x40 }, { 0x84, 0x00 },
    { 0x80, 0x04 }, { 0x80, 0x40 }, { 0x04, 0x08 }, { 0x40, 0x08 },
    { 0x00, 0x48 }, { 0x04, 0x80 }, { 0x40, 0x80 }, { 0x00, 0x84 },
};

static int count_bits(unsigned value)
{
    int bits = 0;
    for (; value != 0u; value >>= 1) {
        bits += (int)(value & 1u);
    }
    return bits;
}

static void test_patterns_match_table(void)
{
    uint8_t slot;
    for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
        struct charlieplex_pattern pattern = charlieplex_slot_pattern(slot);
        CHECK_EQ(pattern.port_a, expected_patterns[slot].port_a);
        CHECK_EQ(pattern.port_d, expected_patterns[slot].port_d);
    }
}

static void test_anode_and_cathode_follow_rule(void)
{
    uint8_t slot;
    for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
        uint8_t board_slot = (uint8_t)(slot % 12);
        uint8_t anode = (uint8_t)(board_slot / 3);
        uint8_t others[3];
        uint8_t count = 0;
        uint8_t line;
        for (line = 0; line < 4; line++) {
            if (line != anode) {
                others[count++] = line;
            }
        }
        CHECK_EQ(charlieplex_anode_line(slot), anode);
        CHECK_EQ(charlieplex_cathode_line(slot), others[board_slot % 3]);
        CHECK(charlieplex_anode_line(slot) != charlieplex_cathode_line(slot));
    }
}

static void test_pattern_shape(void)
{
    /* high and low pin masks per line (index 0..7), in the same order as the board table. */
    static const uint8_t high_pin[8] = { 0, 4, 0, 4, 3, 7, 3, 7 };
    static const uint8_t low_pin[8] = { 1, 5, 1, 5, 2, 6, 2, 6 };
    static const uint8_t uses_port_d[8] = { 0, 0, 1, 1, 0, 0, 1, 1 };
    uint8_t slot;
    uint8_t other;

    for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
        struct charlieplex_pattern pattern = charlieplex_slot_pattern(slot);
        uint8_t line;
        CHECK_EQ(count_bits(pattern.port_a) + count_bits(pattern.port_d), 2);
        for (line = 0; line < 8; line++) {
            unsigned port = uses_port_d[line] ? pattern.port_d : pattern.port_a;
            int high_on = (int)((port >> high_pin[line]) & 1u);
            int low_on = (int)((port >> low_pin[line]) & 1u);
            CHECK(!(high_on && low_on));
        }
        for (other = (uint8_t)(slot + 1); other < BOARD_SLOT_COUNT; other++) {
            struct charlieplex_pattern second = charlieplex_slot_pattern(other);
            CHECK(pattern.port_a != second.port_a || pattern.port_d != second.port_d);
        }
    }
}

static void test_dark_pattern(void)
{
    struct charlieplex_pattern dark = charlieplex_dark_pattern();
    CHECK_EQ(dark.port_a, 0);
    CHECK_EQ(dark.port_d, 0);
}

int main(void)
{
    test_patterns_match_table();
    test_anode_and_cathode_follow_rule();
    test_pattern_shape();
    test_dark_pattern();
    CHECK_FINISH();
}

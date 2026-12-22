#include "charlieplex.h"

#include "board.h"

/*
 * Every line must be on port A or port D because the edge routines write only
 * those two ports. BOARD_LINE_PORT_A / _D are the only names that exist, so a
 * line on any other port fails to compile with an undeclared identifier.
 */
enum { BOARD_LINE_PORT_A = 0, BOARD_LINE_PORT_D = 1 };

struct line_pins {
    uint8_t port;
    uint8_t high_mask;
    uint8_t low_mask;
};

#define LINE_ROW_(name, port, high_bit, low_bit) \
    { BOARD_LINE_PORT_##port, (uint8_t)(1u << (high_bit)), (uint8_t)(1u << (low_bit)) },

static const struct line_pins line_pins_by_index[] = {
    BOARD_LINE_TABLE(LINE_ROW_)
};

#undef LINE_ROW_

#define LINE_COUNT_ (sizeof line_pins_by_index / sizeof line_pins_by_index[0])

typedef char line_count_matches_boards_[
    (LINE_COUNT_ == BOARD_LINES_PER_BOARD * BOARD_LED_BOARD_COUNT) ? 1 : -1];
typedef char slot_count_matches_boards_[
    (BOARD_SLOT_COUNT == BOARD_SLOTS_PER_BOARD * BOARD_LED_BOARD_COUNT) ? 1 : -1];
/* Each anode line has (lines - 1) cathodes, so a board has lines * (lines - 1) slots. */
typedef char slots_match_lines_[
    (BOARD_SLOTS_PER_BOARD == BOARD_LINES_PER_BOARD * (BOARD_LINES_PER_BOARD - 1)) ? 1 : -1];

static void set_bits(struct charlieplex_pattern *pattern, uint8_t port, uint8_t mask)
{
    if (port == BOARD_LINE_PORT_A) {
        pattern->port_a |= mask;
    } else {
        pattern->port_d |= mask;
    }
}

uint8_t charlieplex_anode_line(uint8_t slot)
{
    uint8_t board_slot = (uint8_t)(slot % BOARD_SLOTS_PER_BOARD);
    return (uint8_t)(board_slot / (BOARD_LINES_PER_BOARD - 1));
}

uint8_t charlieplex_cathode_line(uint8_t slot)
{
    uint8_t board_slot = (uint8_t)(slot % BOARD_SLOTS_PER_BOARD);
    uint8_t anode = charlieplex_anode_line(slot);
    uint8_t entry = (uint8_t)(board_slot % (BOARD_LINES_PER_BOARD - 1));
    /* Entries list the other lines in ascending order, so skip the anode's number. */
    return (uint8_t)(entry < anode ? entry : entry + 1);
}

struct charlieplex_pattern charlieplex_slot_pattern(uint8_t slot)
{
    struct charlieplex_pattern pattern = charlieplex_dark_pattern();
    uint8_t first_line = (uint8_t)((slot / BOARD_SLOTS_PER_BOARD) * BOARD_LINES_PER_BOARD);
    const struct line_pins *anode = &line_pins_by_index[first_line + charlieplex_anode_line(slot)];
    const struct line_pins *cathode = &line_pins_by_index[first_line + charlieplex_cathode_line(slot)];

    set_bits(&pattern, anode->port, anode->high_mask);
    set_bits(&pattern, cathode->port, cathode->low_mask);
    return pattern;
}

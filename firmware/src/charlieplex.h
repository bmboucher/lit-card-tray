/*
 * Charlieplexing of the 24 slots over eight lines.
 *
 * Slots 0-11 are on LED board A (lines L0-L3), slots 12-23 on LED board B
 * (lines P0-P3). Within a board, slot i = slot % 12 has the anode on line
 * i / 3 and the cathode on entry i % 3 of the other three lines in ascending
 * order. Portable C (no AVR headers).
 */
#ifndef CHARLIEPLEX_H
#define CHARLIEPLEX_H

#include <stdint.h>

/* Values written to PORTA.OUT and PORTD.OUT. */
struct charlieplex_pattern {
    uint8_t port_a;
    uint8_t port_d;
};

/* Pattern with every line pin low (all lines floating). */
static inline struct charlieplex_pattern charlieplex_dark_pattern(void)
{
    struct charlieplex_pattern pattern = { 0, 0 };
    return pattern;
}

/* Pattern that lights one slot (0..BOARD_SLOT_COUNT-1). */
struct charlieplex_pattern charlieplex_slot_pattern(uint8_t slot);

/* Line number (0..3) within the slot's LED board that is driven high. */
uint8_t charlieplex_anode_line(uint8_t slot);

/* Line number (0..3) within the slot's LED board that is driven low. */
uint8_t charlieplex_cathode_line(uint8_t slot);

#endif /* CHARLIEPLEX_H */

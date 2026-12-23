/*
 * Frames of the LED animations: one brightness byte per slot. Every function clears the whole frame and then
 * lights only slots below `count`, the number of slots in use (1 .. 144). Portable C.
 */
#ifndef ANIMATION_H
#define ANIMATION_H

#include <stdint.h>

#include "board.h"

/* A comet with a fading tail that runs over the slots in use. */
void animation_wake(uint8_t frame[BOARD_SLOT_COUNT], uint32_t elapsed_ms, uint8_t count);

/* Selection animation: slots flicker at random, then the picked slots appear one at a time. */
void animation_draw(uint8_t frame[BOARD_SLOT_COUNT], uint32_t elapsed_ms, uint8_t count,
                    const uint8_t *picks, uint8_t pick_count, uint16_t shuffle_seed);

/* The picked slots, held. */
void animation_show(uint8_t frame[BOARD_SLOT_COUNT], uint8_t count, const uint8_t *picks, uint8_t pick_count);

#endif /* ANIMATION_H */
